import sys, importlib.util
sys.path.insert(0, 'cbb'); sys.path.insert(0, 'experiments/exp011')
spec = importlib.util.spec_from_file_location("rp", "experiments/exp011/replay_2027.py"); rp = importlib.util.module_from_spec(spec); spec.loader.exec_module(rp)
cal = rp.own_calibration("exp011", 2027)
games = rp.prep.load_all(range(rp.prior.CHAIN_START, 2028))
cand = rp.attach_lines(rp.replay(games, 2027, rp.RH.LUCK_W, cal))
cand.to_parquet('/home/claude/scratch/exp012/pred_2027_exp011.parquet')
print(len(cand), cand.date.min(), cand.date.max(), cand.columns.tolist()[:30])
