"""Existing ordinary shopping window, with explicit no-verified-page guidance.
No provider calls, raw data, links recovered from historical reports, or orders.
"""
import argparse
import importlib.util
from full_response import PREV
from source_strategy import historical_pro,research_fallback
from purchase_link import decision as base_decision

def launch(smoke=False):
    historical=historical_pro()
    spec=importlib.util.spec_from_file_location("_source_strategy_ordinary_window",PREV/"purchase_window.py")
    window=importlib.util.module_from_spec(spec);spec.loader.exec_module(window)
    def decide(session,receipt=None):
        d=base_decision(session,None)
        if session.eligible():research_fallback(d,historical)
        return d
    window.decision=decide
    window.load_receipt=lambda:None
    class NoPurchase:
        def open(self,*args,**kwargs):
            raise RuntimeError("no_verified_purchase_link")
    window.webbrowser=NoPurchase()
    return window.gui(smoke=smoke)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--smoke",action="store_true")
    launch(p.parse_args().smoke)
