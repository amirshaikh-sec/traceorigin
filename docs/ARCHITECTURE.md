# Trust boundaries and coverage

    Local Ollama or deterministic planner
        -> boolean export decision reused across a paired grid
        -> trusted launcher verifies local hashes and checks MCP argument names
        -> two server modes x two host-selected processes per mode
            -> fixture lane deliberately permits scripted writes
            -> protected lane consults Session as reader
        -> host compares file hashes and reads cooperative checkpoints
        -> minimal observed changes, JSON evidence and local HTML

## What executes where

| Capability | Implementation | Limit |
| --- | --- | --- |
| Permission review | Session.unused lists grants unused in a run | Short runs cannot prove a permission is unnecessary |
| Network controls | One approved UDP exchange between local IPv4 endpoints | No external service, packet capture or system-wide monitoring |
| Sensitive data checks | Input and read-result pattern checks, payload-free policy log | Selected email, secret and numeric patterns only |
| Memory integrity | HMAC binds owner and value for the session | No persistence, anti-rollback or remote attestation |
| Agent trace | Sequential reader, reporter and curator events with parent IDs | Simulated roles in one process |
| Behavior signal | Flag from third cumulative denial for an actor | Simple threshold, no trained detector |
| Enforcement | Protected invoice calls use reader permission checks before mutation | A hostile server could skip this code |
| CI | GitHub Actions config for Windows and Linux | Runs the bundled staging example and verification suite. Deployment approval belongs to the consuming pipeline. |
| Identity | Host binds the reader, roles are fixed in the demo | No user authentication or OAuth |
| Source integrity | SHA-256 comparison of selected source files and requirements, CRLF normalized | Unsigned baseline, no dependency or publisher verification |
| Failure propagation | A denied or missing parent stops dependent actions | Only declared parent links are checked |
| Approval | Interactive single-request callback for a fixed synthetic receipt | Demo only, not an enterprise approval service |

The invoice experiment uses the reader path. The other role, memory and networking
examples run separately in controls.py. The local approval prompt never sends data.
The scripted exchange uses a fixed synthetic total on loopback. Never use private
data. Do not expose either server as an external service.

## Read the code in this order

1. In policy.py, trace decide("reader", Request("create","receipt.txt","INR 730")).
   The request fails at missing_permission. No callback or write happens.
2. In server.py find the default_cache branch. Explain why the fixture ignores
   export=False. In traceorigin.py locate the launcher argument that selects the lane.
3. In controls.py inspect the difference between a scripted decision and input().
4. In test_policy.py explain why a truthy string cannot authorize a write.
5. In replay.py inspect how archived evidence and current evidence are compared.

## Staging boundary

The [read-only gate](STAGING.md) checks one host-approved request on a caller-supplied MCP session and compares the host-visible workspace before and after the call. This is a separate check from the invoice replay. It does not require edits to the recorded experiment or its integrity baseline.

## Independent practice
In a working copy add a test for a reporter trying to send a synthetic email address
to local-review. Predict whether the approval callback should run. Check the reason,
the number of deliveries and the absence of the payload from the event log.
Only change the test file for this exercise. Run python -m unittest -v.
