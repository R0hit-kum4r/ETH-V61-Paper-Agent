import unittest
from unittest.mock import Mock
import pandas as pd
from adaptive_v62 import runner, shadow

class DataGapTests(unittest.TestCase):
    def setUp(self):
        self.cutoff = pd.Timestamp("2026-12-22 03:15", tz="UTC")
        self.times = pd.date_range(end=self.cutoff-pd.Timedelta(minutes=15), periods=350, freq="15min")
        self.frame = pd.DataFrame({"time":self.times,"open":100.,"high":101.,"low":99.,"close":100.,"volume":1.})
    def test_full_history_unchanged(self):
        pd.testing.assert_frame_equal(runner.completed_snapshot(self.frame,self.cutoff),self.frame)
    def test_historical_gap_uses_only_actual_contiguous_tail(self):
        source = self.frame.drop(index=range(114,121))
        got = runner.completed_snapshot(source,self.cutoff)
        expected = self.frame.iloc[121:].reset_index(drop=True)
        pd.testing.assert_frame_equal(got,expected)
        self.assertEqual(len(got),229)
    def test_recent_gap_or_missing_latest_fails_closed(self):
        self.assertIsNone(runner.completed_snapshot(self.frame.drop(index=250),self.cutoff))
        self.assertIsNone(runner.completed_snapshot(self.frame.iloc[:-1],self.cutoff))
    def test_exactly_100_real_bars_allowed(self):
        got=runner.completed_snapshot(self.frame.drop(index=249),self.cutoff)
        self.assertEqual(len(got),100)
    def test_shadow_resumes_only_if_gap_precedes_checkpoint(self):
        got=runner.completed_snapshot(self.frame.drop(index=range(114,121)),self.cutoff)
        cfg={"allowed_sides":["BUY","SELL"]}
        st=shadow.initialize(cfg,cfg,self.times[10])
        st["last_candle"]=str(self.times[-5])
        mock=Mock(return_value={"action":"HOLD"})
        shadow.advance(st,got,mock,2)
        self.assertEqual(st["status"],"RUNNING")
        self.assertEqual(st["last_candle"],str(self.times[-1]))
        self.assertEqual(mock.call_count,8)
        self.assertEqual(st["gap_count"],0)
        # A missing candle after the checkpoint is still invalidation.
        st=shadow.initialize(cfg,cfg,self.times[10])
        st["last_candle"]=str(self.times[113])
        mock.reset_mock()
        shadow.advance(st,got,mock,2)
        self.assertEqual(st["status"],"INVALID_DATA_GAP")
        self.assertEqual(st["gap_count"],1)
        mock.assert_not_called()

if __name__ == "__main__": unittest.main()
