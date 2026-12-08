from pathlib import Path
import math
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from metrics import calculate_metrics,monthly_payment

class MetricsTests(unittest.TestCase):
    def test_hand_calculated_zero_rate_example(self):
        m=calculate_metrics(300000,2000,100000,0)
        self.assertEqual(m['price_to_income_ratio'],3)
        self.assertEqual(m['rent_to_income_ratio'],.24)
        self.assertAlmostEqual(m['monthly_principal_interest'],240000/360)
        self.assertAlmostEqual(m['mortgage_payment_burden'],.08)
    def test_nonzero_payment_amortizes_to_zero(self):
        payment=monthly_payment(125000,.05)
        balance=100000
        for _ in range(360):balance=balance*(1+.05/12)-payment
        self.assertAlmostEqual(balance,0,places=6)
        self.assertAlmostEqual(payment,536.8216230121399,places=8)
    def test_missing_income_propagates(self):
        m=calculate_metrics(300000,2000,None,.06)
        self.assertTrue(all(m[k] is None for k in ['price_to_income_ratio','rent_to_income_ratio','mortgage_payment_burden']))
        self.assertGreater(m['monthly_principal_interest'],0)
    def test_missing_inputs_do_not_make_zeros(self):
        m=calculate_metrics(None,2000,100000,None)
        self.assertIsNone(m['price_to_income_ratio']);self.assertIsNone(m['mortgage_payment_burden'])
        self.assertEqual(m['rent_to_income_ratio'],.24)
    def test_bad_signs_nonfinite_and_percent_input_rejected(self):
        for bad in [0,-1,float('nan'),float('inf')]:
            with self.subTest(value=bad):
                with self.assertRaises(ValueError):calculate_metrics(300000,2000,bad,.06)
        with self.assertRaisesRegex(ValueError,'annual decimal'):monthly_payment(300000,6.5)
    def test_payment_increases_with_rate_and_decreases_with_downpayment(self):
        self.assertGreater(monthly_payment(300000,.07),monthly_payment(300000,.03))
        self.assertLess(monthly_payment(300000,.06,.4),monthly_payment(300000,.06,.2))
    def test_cash_purchase_and_tiny_rate(self):
        self.assertEqual(monthly_payment(300000,.06,1),0)
        self.assertAlmostEqual(monthly_payment(300000,1e-12),240000/360,places=6)
    def test_assumption_bounds(self):
        for down,term in [(-.1,30),(1.1,30),(.2,0),(.2,30.5)]:
            with self.assertRaises(ValueError):monthly_payment(300000,.06,down,term)

if __name__=='__main__':unittest.main()
