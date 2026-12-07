# Backend architecture and assessment workflow

The diagram shows the **target production architecture**. Backend components and
the trained model were tested together locally using a mocked LLM. Only the model's
Rahti deployment/health is verified here; enhanced agent/MCP rollout, selective
cross-namespace connectivity, real Aitta and frontend integration remain pending.

```mermaid
flowchart LR
    U[User] --> B[Frontend browser - pending]
    B --> F[Frontend server proxy - pending]
    subgraph T[ml-ai-niroj-104 - enhanced deployment pending]
        A[FastAPI agent /chat/query]
        G[Backend guardrails and request-local state]
        M[MCP Streamable HTTP server]
        P[predict_machine_failure]
        Q[calculate_maintenance_priority]
        A --> G
        G -->|authorized tool calls| M
        M --> P
        M --> Q
        M -->|actual tool results and traces| G
        G -->|deterministic answer| A
    end
    F -->|server-side X-Course-Password| A
    G <-->|bounded LLM tool proposals| L[Aitta LLM - live path pending]
    subgraph S[soft-dev-proj]
        N[Selective NetworkPolicy - prepared, unapplied]
        I[Trained model inference API - deployed]
        N -->|TCP 8000| I
    end
    P -->|only matching namespace AND MCP pod labels| N
```

```mermaid
sequenceDiagram
    participant U as User / frontend server
    participant A as Agent guardrails
    participant L as Aitta LLM
    participant P as MCP prediction tool
    participant I as Trained model API
    participant Q as MCP maintenance tool
    U->>A: Question and optional bounded history
    A->>A: Collect user-only measurements; validate units and fields
    alt Missing, conflicting or ambiguous measurements
        A-->>U: Clarification; no prediction call
    else Complete estimate-mode assessment
        A->>L: System prompt, current question, validated measurements
        L-->>A: Tool proposal
        A->>A: Check tool authorization and measurement equality
        A->>P: Six validated flat inputs
        P->>I: POST /predict
        I-->>P: Actual class, probability, threshold, model name
        P-->>A: JSON-text prediction result
        A->>A: Validate and retain current-request prediction
        Note over A,L: LLM may propose maintenance; backend completes it if LLM stops early
        A->>Q: Exact model-returned probability
        Q-->>A: Structured maintenance result
        A->>A: Validate rules, render grounded answer and actual trace
        A-->>U: answer, mode, trace
    end
```

The original FastAPI/MCP harness, authentication and tool loop are preserved.
The LLM proposes actions; backend validation controls execution. A prediction or
maintenance failure stops the assessment rather than producing a guessed result.
General in-scope responses and model-alone restrictions follow deterministic paths.

No database or server-side conversation session exists. User history can contribute
explicit measurements, but neither user probabilities nor historical assistant text
can establish a successful prediction. State is reset for each HTTP request.

The API container copies only shared model schemas and the maintenance contract;
it never loads or retrains the model. The MCP client validates measurements before
HTTP access and validates returned model data. Public SDK middleware prevents
raw argument coercion/filtering; MCP 2.3.0 is pinned because that interface is provisional.

See [API/local setup](agent_api_integration.md) and [deployment operations](../openshift/OPERATIONS.md).
