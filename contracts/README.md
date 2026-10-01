# Shared Contract Schemas

The canonical definitions are the Pydantic models in
`src/vlsi_multi_agent/contracts`.

Generate the JSON Schema documents with:

```bat
py -m vlsi_multi_agent.contracts.export contracts
```

The generated documents are named:

- `task.schema.json`
- `result.schema.json`
- `agent-capability.schema.json`
- `delegation-provenance.schema.json`
- `evidence-record.schema.json`
- `approval-request.schema.json`
- `approval-decision.schema.json`
- `authorization-grant.schema.json`
- `authorization-use.schema.json`

Do not hand-edit generated schemas. Update the Pydantic source and regenerate
them instead.
