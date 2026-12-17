import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import pandas as pd

from adaptive_v62 import feedback, notifications, shadow, daily_report, learning, runner, observations


class TestV62(unittest.TestCase):
    def test_feedback_encrypted_and_deduplicated(self):
        with tempfile.TemporaryDirectory() as d, patch.object(feedback, "FILE", Path(d)/"feedback.enc"), patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN":"fake-test-secret","FEEDBACK_ENCRYPTION_KEY":""}):
            self.assertTrue(feedback.save_reaction(115, "AGREE"))
            self.assertFalse(feedback.save_reaction(115, "AGREE"))
            self.assertNotIn(b"AGREE", feedback.FILE.read_bytes())
            self.assertEqual(feedback.load_feedback(), {"115":"AGREE"})
            feedback.save_reaction(115, "DISAGREE")
            self.assertEqual(feedback.load_feedback(), {"115":"DISAGREE"})

    def test_poll_existing_chart_and_wrong_chat(self):
        update = lambda n, chat, reaction: {"update_id":n, "callback_query":{"id":str(n),"data":reaction,"message":{"chat":{"id":chat},"caption":"🧪 ETH V62 PAPER TRADE #115"}}}
        with tempfile.TemporaryDirectory() as d, patch.object(notifications,"OFFSET_FILE",Path(d)/"offset.json"), patch.object(feedback,"FILE",Path(d)/"feedback.enc"), patch.dict(os.environ,{"TELEGRAM_BOT_TOKEN":"fake","TELEGRAM_CHAT_ID":"42","FEEDBACK_ENCRYPTION_KEY":""}):
            calls=[]
            def api(method, token, payload=None, files=None):
                calls.append(method)
                if method=="getUpdates": return [update(1,42,"AGREE"),update(2,999,"DISAGREE"),update(3,42,"UNKNOWN")]
                if method=="answerCallbackQuery": raise RuntimeError("expired")
                return {}
            with patch.object(notifications,"_telegram",side_effect=api):
                notifications.poll_feedback()
            self.assertEqual(feedback.load_feedback(), {"115":"AGREE"})
            self.assertEqual(json.loads(notifications.OFFSET_FILE.read_text())["offset"],4)
            self.assertEqual(calls.count("sendMessage"),1)

    def test_shadow_conservative_stop_and_cost(self):
        arm={"params":{"allowed_sides":["BUY","SELL"]},"open":None,"closed":[]}
        now=pd.Timestamp("2026-12-17 00:00",tz="UTC")
        c={"time":now,"open":100,"high":101,"low":99}
        signal=lambda _: {"action":"BUY","entry":100,"stop_loss":98,"take_profit":106}
        shadow.close_or_open(arm,c,signal,2,10)
        self.assertIsNotNone(arm["open"])
        shadow.close_or_open(arm,{"time":now+pd.Timedelta(minutes=15),"open":100,"high":107,"low":97},lambda _:{"action":"HOLD"},2,10)
        self.assertIsNone(arm["open"])
        self.assertAlmostEqual(arm["closed"][0]["gross_r"],-1)
        self.assertLess(arm["closed"][0]["R"],-1)

    def test_shadow_rejects_missing_data(self):
        end=pd.Timestamp("2026-12-17 00:00",tz="UTC")
        st=shadow.initialize({}, {}, end-pd.Timedelta(minutes=30))
        frame=pd.DataFrame({"time":pd.date_range(end=end,periods=100,freq="15min")})
        frame=frame[frame["time"]!=end-pd.Timedelta(minutes=15)]
        shadow.advance(st,frame,lambda *_:{"action":"HOLD"},2)
        self.assertEqual(st["status"],"INVALID_DATA_GAP")

    def test_daily_report_once(self):
        data=pd.DataFrame([{"trade_id":1,"entry_time":"2026-12-16T08:00Z","exit_time":"2026-12-16T09:00Z","status":"CLOSED","R":-1}])
        now=pd.Timestamp("2026-12-17 07:00",tz="Asia/Kolkata")
        with tempfile.TemporaryDirectory() as d, patch.object(daily_report,"MARKER",Path(d)/"sent.json"), patch.object(feedback,"FILE",Path(d)/"feedback.enc"), patch.dict(os.environ,{"TELEGRAM_BOT_TOKEN":"fake","TELEGRAM_CHAT_ID":"42"}), patch.object(daily_report,"_telegram",return_value={}) as send:
            self.assertTrue(daily_report.maybe_send_report(data,now))
            self.assertFalse(daily_report.maybe_send_report(data,now))
            self.assertEqual(send.call_count,1)
            self.assertIn("1L",send.call_args.args[2]["text"])

    def test_paper_cycle_entry_then_loss_without_hold_alert(self):
        import v61_cloud_agent as v61
        from contextlib import ExitStack
        end=pd.Timestamp.now(tz="UTC").floor("15min")-pd.Timedelta(minutes=15)
        times=pd.date_range(end=end,periods=350,freq="15min")
        frame=pd.DataFrame({"time":times,"open":100.,"close":100.,"low":99.5,"high":100.5,"volume":1.})
        journal=v61.journal.iloc[:0].copy()
        signal={"action":"BUY","entry":100.,"stop_loss":99.,"take_profit":103.,"reason":"zone age 3.0h"}
        with tempfile.TemporaryDirectory() as d, ExitStack() as st:
            cfg=json.loads(runner.CONFIG_PATH.read_text())
            cfg["parameters"].update(rr=3,max_zone_age_hours=24,allowed_sides=["BUY","SELL"])
            cfg_path=Path(d)/"config.json"
            cfg_path.write_text(json.dumps(cfg))
            st.enter_context(patch.object(runner,"CONFIG_PATH",cfg_path))
            for obj,name,val in [(v61,"journal",journal),(v61,"get_live_candles",lambda:frame.copy()),(v61,"get_v61_live_signal",lambda:signal.copy()),(v61,"save_paper_journal",lambda:None),(shadow,"load",lambda:{"status":"PASSED"}),(notifications,"poll_feedback",lambda:None),(daily_report,"maybe_send_report",lambda *_:False),(observations,"FILE",Path(d)/"obs.csv")]:
                st.enter_context(patch.object(obj,name,val))
            alert=st.enter_context(patch.object(notifications,"notify_trade"))
            old_get=v61.get_live_candles
            old_signal=v61.get_v61_live_signal
            runner.main()
            self.assertEqual(len(v61.journal),1)
            self.assertEqual(v61.journal.iloc[0]["status"],"OPEN")
            self.assertEqual(alert.call_count,1)
            # Simulate the position entered on the preceding candle. Both SL/TP
            # touched on the newest candle; V61 must count a loss.
            v61.journal.loc[0,["entry_time","signal_time"]]=end-pd.Timedelta(minutes=15)
            frame.loc[frame.index[-1],["low","high"]]=[98.,104.]
            v61.get_live_candles=old_get
            signal.update(action="HOLD",stop_loss=0.,take_profit=0.,reason="no setup")
            v61.get_v61_live_signal=old_signal
            runner.main()
            self.assertEqual(v61.journal.iloc[0]["outcome"],"LOSS")
            self.assertEqual(float(v61.journal.iloc[0]["R"]),-1.)
            self.assertEqual(alert.call_count,1)

    def test_learning_does_not_promote_from_journal(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            cfg=json.loads(learning.CONFIG.read_text())
            cfg["parameters"].update(rr=3,max_zone_age_hours=24,allowed_sides=["BUY","SELL"])
            cfg.update(active_strategy="v61-baseline",previous_strategy=None,deployed_at=None)
            (p/"config.json").write_text(json.dumps(cfg))
            with patch.object(learning,"CONFIG",p/"config.json"),patch.object(learning,"STATE",p/"state.json"),patch.object(learning,"REPORT_DIR",p/"reports"),patch.object(shadow,"FILE",p/"validation.json"):
                learning.main()
                after=json.loads((p/"config.json").read_text())
                self.assertEqual(after,cfg)


if __name__=="__main__":
    unittest.main()
