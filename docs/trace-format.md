# Trace format

AgentDiff traces are UTF-8 JSON objects with `schema_version`, `trace_id`, and
an ordered `steps` array. Version 1 is currently supported.

```json
{
  "schema_version": 1,
  "trace_id": "run-001",
  "steps": [
    {
      "tool": "search",
      "arguments": {"query": "weather in Paris"},
      "output": {"temperature_c": 18},
      "tokens": {"input": 120, "output": 24},
      "latency_ms": 83
    },
    {
      "tool": null,
      "arguments": null,
      "output": "It is 18 C in Paris.",
      "tokens": {"input": 35, "output": 12},
      "latency_ms": 41
    }
  ]
}
```

| Field | Type | Meaning |
| --- | --- | --- |
| `schema_version` | integer | Required format version; must be `1`. |
| `trace_id` | string | Required label for the recorded run. |
| `steps` | array of step objects | Required ordered sequence; an empty array is valid. |
| `tool` | string or null | Tool name for a call; null marks a non-tool step. |
| `arguments` | any JSON value or null | Arguments supplied to the step, when available. |
| `output` | any JSON value or null | Step output, when available. |
| `tokens` | usage object or null | Optional measured token counts. |
| `latency_ms` | non-negative number or null | Optional measured latency in milliseconds. |

A usage object has required non-negative integer `input` and `output` fields.
Arguments and outputs may contain any JSON value, including arrays, objects,
strings, numbers, booleans, and null. Omitted `tokens` and `latency_ms` remain
unavailable (`None` in Python); they are never interpreted as zero. A tool call
is any step whose `tool` value is not null. Examples are in `examples/`.
