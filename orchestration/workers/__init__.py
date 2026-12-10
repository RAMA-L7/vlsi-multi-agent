"""WEFT Domain Workers — real wrappers around the 10 specialist agents.

Each worker loads its agent from agents/<id>/adapters/agent.py via
agent_runner.load_agent_result (unique module names, no import collisions)
and adds orchestration metadata to the EvidenceBundle.
"""
