# Editable flow source

```mermaid
flowchart TD
    S([Start]) --> C[Calling agent: record response and consent]
    C -->|Confirm / reschedule / urgent| D[Detail agent: validated JSON]
    C -->|Cancel / invalid / no answer / opt-out / closed| X[Decision agent]
    D -->|Supported or unknown customer question| R[FAQ retrieval]
    D -->|No question / safety or consent priority| X
    R --> X
    X -->|Escalation required| H[Human handoff node]
    X -->|Otherwise| P[Commit SQL response + schedule + outbox]
    H --> P
    P --> M[Idempotent MongoDB document delivery]
    M --> E([End])
```

Database transactions start before graph execution; the commit is after the graph returns. Mongo delivery runs after SQL commit. The local simulator records audit documents in its SQLite outbox when MongoDB is not configured.
