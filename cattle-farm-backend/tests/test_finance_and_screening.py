import unittest
from datetime import datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database import Base
from models import Farm, FinanceRecord, User
from routers.finance import finance_dashboard, pl_report
from routers.milk import MilkTestInput, classify_milk


class FinanceDashboardTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.session = sessionmaker(bind=self.engine)()
        farm = Farm(name="Test farm")
        self.session.add(farm)
        self.session.flush()
        self.user = User(
            full_name="Test Owner",
            email="owner@example.test",
            phone="+10000000000",
            password_hash="test-hash",
            farm_id=farm.id,
        )
        self.session.add(self.user)
        self.session.commit()

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def test_dashboard_aggregates_local_day_sales_and_expenses(self):
        now = datetime.now()
        self.session.add_all([
            FinanceRecord(
                record_type="milk_sale",
                description="Today's milk sale",
                amount=95,
                litres=2.5,
                price_per_litre=38,
                farm_id=self.user.farm_id,
                created_at=now.replace(hour=12, minute=0, second=0, microsecond=0),
            ),
            FinanceRecord(
                record_type="feed",
                description="Feed",
                amount=-20,
                farm_id=self.user.farm_id,
                created_at=now.replace(hour=13, minute=0, second=0, microsecond=0),
            ),
        ])
        self.session.commit()

        result = finance_dashboard(self.user, self.session)

        self.assertEqual(result["today"], {"income": 95, "expenses": 20})
        self.assertEqual(result["this_month"]["net"], 75)
        self.assertEqual(result["daily_milk_sales"][-1]["date"], now.date().isoformat())
        self.assertEqual(result["daily_milk_sales"][-1]["litres"], 2.5)

    def test_p_and_l_returns_frontend_fields_and_category_totals(self):
        now = datetime.now()
        self.session.add_all([
            FinanceRecord(
                record_type="milk_sale",
                description="Sale",
                amount=120,
                litres=3,
                farm_id=self.user.farm_id,
                created_at=now,
            ),
            FinanceRecord(
                record_type="medicine",
                description="Treatment",
                amount=-25,
                farm_id=self.user.farm_id,
                created_at=now - timedelta(minutes=1),
            ),
        ])
        self.session.commit()

        result = pl_report(now.year, now.month, self.user, self.session)

        self.assertEqual(result["income"], 120)
        self.assertEqual(result["expenses"], 25)
        self.assertEqual(result["net"], 95)
        self.assertEqual(result["milk_litres"], 3)
        self.assertEqual(result["breakdown"], {"milk_sale": 120, "medicine": -25})

class MilkScreeningTests(unittest.TestCase):
    def test_within_range_readings_pass_without_using_an_ml_classifier(self):
        payload = MilkTestInput(
            fat_percent=4.2,
            snf_percent=8.5,
            ph_level=6.7,
            temperature=8,
            adulteration=0.05,
            bacteria_count=50,
        )

        verdict, score, reasons = classify_milk(payload)

        self.assertEqual(verdict, "pass")
        self.assertEqual(score, 100)
        self.assertEqual(reasons, [])

    def test_out_of_range_reading_is_reported_as_follow_up(self):
        payload = MilkTestInput(
            fat_percent=4.2,
            snf_percent=8.5,
            ph_level=7.1,
            temperature=8,
            adulteration=0.05,
            bacteria_count=50,
        )

        verdict, score, reasons = classify_milk(payload)

        self.assertEqual(verdict, "fail")
        self.assertEqual(score, 83.3)
        self.assertEqual(len(reasons), 1)
        self.assertIn("pH", reasons[0])


if __name__ == "__main__":
    unittest.main()
