import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, get_db
from main import app
from models import Cattle


ORIGIN = "http://localhost:5173"


class PrivateFarmAccountTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.session_factory = sessionmaker(bind=self.engine)

        def override_get_db():
            db = self.session_factory()
            try:
                yield db
            finally:
                db.close()

        self.previous_override = app.dependency_overrides.get(get_db)
        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)
        self.other_client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.other_client.close()
        if self.previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = self.previous_override
        self.engine.dispose()

    def csrf_headers(self, client):
        response = client.get("/api/auth/csrf")
        self.assertEqual(response.status_code, 200)
        return {"Origin": ORIGIN, "X-CSRF-Token": response.json()["csrf_token"]}

    def signup(self, client, email, farm_name):
        headers = self.csrf_headers(client)
        return client.post(
            "/api/auth/signup",
            headers=headers,
            json={
                "full_name": "Farm Owner",
                "email": email,
                "phone": "+1 555 0100",
                "farm_name": farm_name,
                "password": "a-long-test-password",
            },
        )

    def test_api_requires_authentication_and_csrf_for_writes(self):
        self.assertEqual(self.client.get("/api/health/cattle").status_code, 401)
        self.assertEqual(
            self.client.post("/api/health/cattle", json={"tag_number": "A-1"}).status_code,
            403,
        )

    def test_signup_scopes_records_and_hides_legacy_rows(self):
        legacy_db = self.session_factory()
        legacy_db.add(Cattle(tag_number="LEGACY-1", name="Unassigned animal"))
        legacy_db.commit()
        legacy_db.close()

        first_signup = self.signup(self.client, "first@example.test", "First farm")
        second_signup = self.signup(self.other_client, "second@example.test", "Second farm")
        self.assertEqual(first_signup.status_code, 201)
        self.assertEqual(second_signup.status_code, 201)

        create_response = self.client.post(
            "/api/health/cattle",
            headers=self.csrf_headers(self.client),
            json={"tag_number": "A-1", "name": "First farm animal"},
        )
        self.assertEqual(create_response.status_code, 200)
        cattle_id = create_response.json()["id"]

        self.assertEqual(self.client.get("/api/health/cattle").json()[0]["id"], cattle_id)
        self.assertEqual(self.other_client.get("/api/health/cattle").json(), [])
        self.assertEqual(self.other_client.get(f"/api/health/cattle/{cattle_id}").status_code, 404)
        duplicate_tag = self.other_client.post(
            "/api/health/cattle",
            headers=self.csrf_headers(self.other_client),
            json={"tag_number": "A-1", "name": "Second farm animal"},
        )
        self.assertEqual(duplicate_tag.status_code, 200)
        self.assertNotEqual(duplicate_tag.json()["id"], cattle_id)

        cross_farm_health = self.other_client.post(
            "/api/health/predict",
            headers=self.csrf_headers(self.other_client),
            json={
                "cattle_id": cattle_id,
                "temperature": 38.5,
                "heart_rate": 60,
                "respiratory_rate": 20,
                "milk_yield": 10,
                "body_condition": 3,
                "activity_level": 5,
            },
        )
        self.assertEqual(cross_farm_health.status_code, 404)

        cross_farm_expense = self.other_client.post(
            "/api/finance/expense",
            headers=self.csrf_headers(self.other_client),
            json={
                "cattle_id": cattle_id,
                "record_type": "feed",
                "description": "Cross-farm check",
                "amount": 10,
            },
        )
        self.assertEqual(cross_farm_expense.status_code, 404)

        cross_farm_milk_test = self.other_client.post(
            "/api/milk/test",
            headers=self.csrf_headers(self.other_client),
            json={
                "cattle_id": cattle_id,
                "fat_percent": 4,
                "snf_percent": 8.5,
                "ph_level": 6.7,
                "temperature": 8,
                "adulteration": 0.05,
                "bacteria_count": 50,
            },
        )
        self.assertEqual(cross_farm_milk_test.status_code, 404)

        cross_farm_vet = self.other_client.post(
            "/api/vet/first-aid",
            headers=self.csrf_headers(self.other_client),
            json={"cattle_id": cattle_id, "symptoms": "Animal is not eating."},
        )
        self.assertEqual(cross_farm_vet.status_code, 404)

        self.assertEqual(
            self.other_client.get("/api/health/dashboard-stats").json()["total_cattle"],
            1,
        )
        self.assertEqual(self.client.get("/api/health/dashboard-stats").json()["total_cattle"], 1)

    def test_signout_revokes_session(self):
        self.assertEqual(self.signup(self.client, "owner@example.test", "Owner farm").status_code, 201)
        signin = self.client.post(
            "/api/auth/signin",
            headers=self.csrf_headers(self.client),
            json={"email": "OWNER@example.test", "password": "a-long-test-password"},
        )
        self.assertEqual(signin.status_code, 200)
        self.assertNotIn("password_hash", signin.json()["user"])

        updated = self.client.patch(
            "/api/auth/profile",
            headers=self.csrf_headers(self.client),
            json={"phone": "+1 555 0200", "farm_name": "Updated farm"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["user"]["phone"], "+1 555 0200")
        self.assertEqual(updated.json()["user"]["farm_name"], "Updated farm")

        response = self.client.post(
            "/api/auth/signout",
            headers=self.csrf_headers(self.client),
        )
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_vet_case_remains_successful_when_live_update_fails(self):
        self.assertEqual(self.signup(self.client, "vet-owner@example.test", "Vet farm").status_code, 201)

        with (
            patch(
                "routers.vet.get_ai_response",
                new_callable=AsyncMock,
                return_value=("Safe guidance for this test.", "offline"),
            ),
            patch.object(app.state.sio, "emit", new_callable=AsyncMock, side_effect=RuntimeError("socket unavailable")),
        ):
            response = self.client.post(
                "/api/vet/first-aid",
                headers=self.csrf_headers(self.client),
                json={"symptoms": "The animal is eating less than usual."},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["message"], "Case saved. Contact a veterinarian for diagnosis or treatment.")
        cases = self.client.get("/api/vet/consultations").json()
        self.assertEqual(len(cases), 1)
        self.assertEqual(cases[0]["symptoms"], "The animal is eating less than usual.")


if __name__ == "__main__":
    unittest.main()
