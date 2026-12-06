import unittest
from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, get_db
from main import app
from models import (
    Buyer,
    Cattle,
    DemoSampleExpansion,
    DemoSampleSeed,
    FinanceRecord,
    HealthRecord,
    MilkTest,
    User,
)


ORIGIN = "http://localhost:5173"


class SampleDataTests(unittest.TestCase):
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
        return client.post(
            "/api/auth/signup",
            headers=self.csrf_headers(client),
            json={
                "full_name": "Farm Owner",
                "email": email,
                "phone": "+1 555 0100",
                "farm_name": farm_name,
                "password": "a-long-test-password",
            },
        )

    def test_sample_data_is_farm_scoped_idempotent_and_visible_in_reports(self):
        self.assertEqual(self.signup(self.client, "owner@example.test", "Owner farm").status_code, 201)
        self.assertEqual(self.signup(self.other_client, "other@example.test", "Other farm").status_code, 201)

        original_cattle = self.client.post(
            "/api/health/cattle",
            headers=self.csrf_headers(self.client),
            json={"tag_number": "REAL-1", "name": "Existing animal"},
        )
        self.assertEqual(original_cattle.status_code, 200)

        response = self.client.post(
            "/api/demo/sample-data",
            headers=self.csrf_headers(self.client),
            json={},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["already_loaded"])
        self.assertEqual(response.json()["counts"], {
            "cattle": 10,
            "health_records": 40,
            "milk_tests": 30,
            "milk_sales": 64,
            "expenses": 60,
            "buyers": 3,
        })
        self.assertEqual(self.client.get("/api/demo/status").json(), {"loaded": True})

        cattle = self.client.get("/api/health/cattle").json()
        self.assertEqual(len(cattle), 11)
        self.assertIn("REAL-1", [animal["tag_number"] for animal in cattle])
        self.assertEqual(
            sum(animal["tag_number"].startswith("SAMPLE-") for animal in cattle),
            10,
        )

        health_records = self.client.get(
            "/api/health/recent-records",
            params={"limit": 100},
        ).json()
        self.assertEqual(len(health_records), 40)
        self.assertTrue(all(record["tag_number"].startswith("SAMPLE-") for record in health_records))
        self.assertIn("medium", [record["risk_label"] for record in health_records])

        milk_tests = self.client.get("/api/milk/tests").json()
        self.assertEqual(len(milk_tests), 30)
        self.assertEqual(sum(test["verdict"] == "fail" for test in milk_tests), 1)

        buyers = self.client.get("/api/finance/buyers").json()
        self.assertEqual(len(buyers), 3)
        self.assertTrue(all(buyer["name"].startswith("Sample Buyer") for buyer in buyers))

        ranking = self.client.get("/api/finance/animal-ranking").json()
        self.assertEqual(ranking["total_cattle"], 11)
        self.assertEqual(
            sum(animal["tag_number"].startswith("SAMPLE-") for animal in ranking["animals"]),
            10,
        )
        ledger = self.client.get("/api/finance/ledger", params={"limit": 500}).json()
        self.assertEqual(len(ledger), 124)
        current_report = self.client.get("/api/finance/pl-report").json()
        self.assertGreater(current_report["transaction_count"], 0)
        previous_month = datetime.now().replace(day=1) - timedelta(days=1)
        previous_report = self.client.get(
            "/api/finance/pl-report",
            params={"year": previous_month.year, "month": previous_month.month},
        ).json()
        self.assertGreater(previous_report["transaction_count"], 0)

        other_cattle = self.other_client.get("/api/health/cattle").json()
        self.assertEqual(other_cattle, [])
        self.assertEqual(self.other_client.get("/api/demo/status").json(), {"loaded": False})

        repeated = self.client.post(
            "/api/demo/sample-data",
            headers=self.csrf_headers(self.client),
            json={},
        )
        self.assertEqual(repeated.status_code, 200)
        self.assertTrue(repeated.json()["already_loaded"])
        self.assertEqual(len(self.client.get("/api/health/cattle").json()), 11)

    def test_existing_four_cow_sample_dataset_expands_once(self):
        self.assertEqual(self.signup(self.client, "owner@example.test", "Owner farm").status_code, 201)
        db = self.session_factory()
        user = db.query(User).filter(User.email == "owner@example.test").one()
        db.add(DemoSampleSeed(farm_id=user.farm_id))
        legacy_cattle = [
            Cattle(
                tag_number=f"SAMPLE-{index:03d}",
                name=f"Sample cow {index}",
                farm_node="sample-herd",
                farm_id=user.farm_id,
            )
            for index in range(1, 5)
        ]
        db.add_all(legacy_cattle)
        db.flush()
        original_health = HealthRecord(
            cattle_id=legacy_cattle[0].id,
            temperature=38.6,
            heart_rate=58,
            respiratory_rate=23,
            milk_yield=11,
            body_condition=3,
            activity_level=6,
            risk_score=0.1,
            risk_label="low",
            farm_node="sample-herd",
            farm_id=user.farm_id,
            recorded_at=datetime.now() - timedelta(days=100),
        )
        db.add(original_health)
        db.add(MilkTest(
            cattle_id=legacy_cattle[0].id,
            fat_percent=4.2,
            snf_percent=8.4,
            ph_level=6.7,
            temperature=8,
            adulteration=0.05,
            bacteria_count=50,
            verdict="pass",
            purity_score=100,
            farm_id=user.farm_id,
            tested_at=datetime.now() - timedelta(days=100),
        ))
        db.add(FinanceRecord(
            cattle_id=legacy_cattle[0].id,
            record_type="milk_sale",
            description="SAMPLE DATA — legacy sale",
            amount=40,
            litres=1,
            price_per_litre=40,
            farm_id=user.farm_id,
            created_at=datetime.now() - timedelta(days=100),
        ))
        db.add_all([
            Buyer(name=f"Sample Buyer {letter}", buyer_type="dairy", farm_id=user.farm_id)
            for letter in ("A", "B", "C")
        ])
        db.commit()
        original_health_id = original_health.id
        db.close()

        self.assertEqual(self.client.get("/api/demo/status").json(), {"loaded": False})
        expanded = self.client.post(
            "/api/demo/sample-data",
            headers=self.csrf_headers(self.client),
            json={},
        )

        self.assertEqual(expanded.status_code, 200)
        self.assertFalse(expanded.json()["already_loaded"])
        self.assertEqual(len(self.client.get("/api/health/cattle").json()), 10)
        health_records = self.client.get(
            "/api/health/recent-records",
            params={"limit": 100},
        ).json()
        self.assertEqual(len(health_records), 25)
        self.assertIn(original_health_id, [record["id"] for record in health_records])
        self.assertEqual(len(self.client.get("/api/milk/tests").json()), 19)
        self.assertEqual(
            len(self.client.get("/api/finance/ledger", params={"limit": 500}).json()),
            67,
        )
        self.assertEqual(len(self.client.get("/api/finance/buyers").json()), 3)
        self.assertEqual(self.client.get("/api/demo/status").json(), {"loaded": True})

        repeated = self.client.post(
            "/api/demo/sample-data",
            headers=self.csrf_headers(self.client),
            json={},
        )
        self.assertEqual(repeated.status_code, 200)
        self.assertTrue(repeated.json()["already_loaded"])
        self.assertEqual(len(self.client.get("/api/health/cattle").json()), 10)

    def test_existing_sample_dataset_rejects_conflicting_extension_tag(self):
        self.assertEqual(self.signup(self.client, "owner@example.test", "Owner farm").status_code, 201)
        db = self.session_factory()
        user = db.query(User).filter(User.email == "owner@example.test").one()
        db.add(DemoSampleSeed(farm_id=user.farm_id))
        db.add_all([
            Cattle(
                tag_number=f"SAMPLE-{index:03d}",
                name=f"Sample cow {index}",
                farm_id=user.farm_id,
            )
            for index in range(1, 5)
        ])
        db.add(Cattle(
            tag_number="SAMPLE-005",
            name="Owner animal",
            farm_id=user.farm_id,
        ))
        farm_id = user.farm_id
        db.commit()
        db.close()

        response = self.client.post(
            "/api/demo/sample-data",
            headers=self.csrf_headers(self.client),
            json={},
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(len(self.client.get("/api/health/cattle").json()), 5)
        self.assertEqual(self.client.get("/api/finance/buyers").json(), [])
        self.assertEqual(self.client.get("/api/demo/status").json(), {"loaded": False})
        db = self.session_factory()
        self.assertIsNone(
            db.query(DemoSampleExpansion.id)
            .filter(DemoSampleExpansion.farm_id == farm_id)
            .first()
        )
        db.close()

    def test_sample_tag_conflict_does_not_add_partial_data(self):
        self.assertEqual(self.signup(self.client, "owner@example.test", "Owner farm").status_code, 201)
        registered = self.client.post(
            "/api/health/cattle",
            headers=self.csrf_headers(self.client),
            json={"tag_number": "SAMPLE-001", "name": "Owner's animal"},
        )
        self.assertEqual(registered.status_code, 200)

        response = self.client.post(
            "/api/demo/sample-data",
            headers=self.csrf_headers(self.client),
            json={},
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(len(self.client.get("/api/health/cattle").json()), 1)
        self.assertEqual(self.client.get("/api/finance/buyers").json(), [])
        self.assertEqual(self.client.get("/api/demo/status").json(), {"loaded": False})

    def test_video_room_uses_unique_shareable_links_and_requires_auth(self):
        self.assertEqual(self.client.get("/api/demo/status").status_code, 401)
        self.assertEqual(self.signup(self.client, "owner@example.test", "Owner farm").status_code, 201)

        first = self.client.post(
            "/api/vet/video-room",
            headers=self.csrf_headers(self.client),
            json={},
        )
        second = self.client.post(
            "/api/vet/video-room",
            headers=self.csrf_headers(self.client),
            json={},
        )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertNotEqual(first.json()["room"], second.json()["room"])
        self.assertTrue(first.json()["url"].startswith("https://meet.jit.si/gau-raksha-"))
        self.assertIn("does not contact or invite", first.json()["note"])


if __name__ == "__main__":
    unittest.main()
