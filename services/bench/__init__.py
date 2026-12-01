"""Bench: cases with fixed test steps and desired results, and runs that try to reproduce them.

    kct = boot()
    kct.bench_cases.import_json("cases.json")          seed cases (or create / update one by one)
    kct.bench_cases.upload_evidence("KC-0472", [...])  evidence of a case
    run = kct.bench_runs.launch("KC-0472")             the AI answers the test steps
    run.result                                         RunResult: the contract other apps get
    run.score                                          RunScore: how close it is to the desired results

See services/bench/data.py (cases), contract.py (results) and docs/contracts/.
"""
