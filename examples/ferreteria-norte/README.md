# Example: Ferreteria Norte SRL (fictional)

A made-up hardware store with 14 employees, used to build and test cyber mode. Its documents
describe the network, devices, services, data, accounts, roles, vendors, security measures,
past incidents and the incident response plan, with weaknesses planted on purpose.

| File | Contents |
|---|---|
| 01-it-overview.md | Network, devices, services, data |
| 02-accounts-and-people.md | Roles, accounts, vendors |
| 03-security-and-incidents.md | Controls, detection, threats, past incidents, response plan |
| expected-graph.json | Answer key: entities and links a correct graph must contain |

## Build and check the graph

With the app running (`npm run dev`):

```
python scripts/cyber/pipeline.py graph --mode cyber --name "Ferreteria Norte" \
  --question "Which attack paths could reach the business's critical data and money?" \
  examples/ferreteria-norte/0*.md
python scripts/cyber/check_graph.py GRAPH_ID examples/ferreteria-norte/expected-graph.json --show
```

With gpt-4o-mini, four builds in a row found 45–46 of 46 expected entities and 13–14 of 14 expected
links (about 75 entities, 200+ links, 25 weaknesses). The unsupported Windows 10 on the
Accounting PC is the weakness most often missed.
