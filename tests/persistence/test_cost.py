from __future__ import annotations

import json
from codecli.persistence.cost import CostTracker

def test_cost_tracker_add_record(tmp_path):
    history_file = tmp_path / "cost_history.json"
    tracker = CostTracker(history_file)
    
    tracker.add_record("gpt-4o", 100, 200, 0.05)
    
    assert history_file.exists()
    
    content = history_file.read_text(encoding="utf-8").strip()
    record = json.loads(content)
    
    assert record["model"] == "gpt-4o"
    assert record["input_tokens"] == 100
    assert record["output_tokens"] == 200
    assert record["cost_usd"] == 0.05
    assert "timestamp" in record

def test_cost_tracker_add_multiple_records(tmp_path):
    history_file = tmp_path / "cost_history.json"
    tracker = CostTracker(history_file)
    
    tracker.add_record("gpt-4o", 100, 200, 0.05)
    tracker.add_record("claude-3-haiku", 50, 50, 0.01)
    
    lines = history_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    
    record2 = json.loads(lines[1])
    assert record2["model"] == "claude-3-haiku"
