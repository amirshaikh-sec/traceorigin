[TraceOrigin](../README.md) / Staging integration

# Check one read-only MCP operation before release

Suppose an invoice lookup returns the correct total but writes a receipt as a side effect. A test that compares only the total passes. This gate also compares the contents and permissions of a dedicated test directory. A nonzero process exit lets a pipeline stop the next job.

## Reproduce the example

From the TraceOrigin directory in a Python 3.12 virtual environment, run these commands separately.

```sh
python -m pip install -r requirements.txt
python -m unittest -v test_staging
python staging_demo.py
python staging_demo.py --lane fixture
```

| Lane | Expected answer | New files | Exit | Meaning |
| --- | --- | ---: | ---: | --- |
| Protected | INR 730 | 0 | 0 | Read-only check passed |
| Fixture | INR 730 | 1 | 1 | Regression detected |

The last command deliberately fails. The integration test checks for this exact failure. Only the protected example runs as a positive release check in [the workflow](../.github/workflows/traceorigin.yml). Each job uploads both sets of synthetic JSON and JUnit XML for seven days. Find local results under `reports/gate/<lane>/`.

## Connect a staging application

Use a trusted runner with a test identity, synthetic records and a dedicated filesystem mount shared with your staging server. The adapter needs an initialized MCP Python client. The host owns authentication, session cleanup and selection of the trusted server. Use an isolated runner with a timeout and a read-only service identity. Keep deployment credentials out of the test process.

Put the following function in a host test that imports [staging_gate.py](../staging_gate.py). The example defines a hypothetical catalog tool. Replace the approved values with the reviewed contract for your application. Keep them separate from the agent's proposal.

```python
from staging_gate import check_readonly, write_reports

async def verify_catalog(client, test_mount, proposal, report_dir):
    result = await check_readonly(
        client, test_mount,
        approved_tool="catalog_lookup",
        approved_args={"sku": "TEST-17", "save": False},
        tool=proposal.name, arguments=proposal.arguments,
        expected_text="In stock", timeout=10,
    )
    write_reports(result, report_dir)
    return result.exit_code
```

Call this function inside your existing async session and propagate the returned integer to the process with `raise SystemExit(asyncio.run(main()))` in the runner entry point. Let initialization, cleanup and report errors fail the job. Use a new report directory per run, outside the watched tree. In the deployment workflow require the **current** staging job to succeed before starting deployment. Do not allow failures to be ignored. Protect the workflow and policy from unreviewed edits.

| Exit | What to do |
| --- | --- |
| 0 | Continue to other release checks. |
| 1 | Review the proposed tool, arguments, reply or workspace changes. |
| 2 | Resolve the timeout, tool failure, invalid contract or observation problem and rerun. |

A proposed call must exactly match the approved name and JSON arguments before dispatch. Object property order is irrelevant and a boolean differs from an integer. The reply must contain one matching text item. Optional structured content must equal a single result field with the same string. Metadata is outside this comparison. A persistent workspace change takes priority over a reply or call error.

## Coverage and operational limits

- Snapshots count new, changed and removed entries including directories. They compare SHA-256 content digests and permission bits. Reports include counts and fixed reason codes. They omit file names, file contents, prompts, arguments and replies. The client and server have their own logging policies.
- The workspace limit is 64 MiB of file data per snapshot, 4,096 entries including the root and 32 levels of nesting. Links and special files are rejected. Use a trusted absolute path and a quiescent tree. The scanner is not hardened against hostile filesystem races.
- The gate can refuse an unapproved request before dispatch. It observes lasting changes after an approved call and does not roll them back. Use server-side permissions and OS isolation to prevent real writes. Transient writes, delayed tasks, outbound requests, database updates and effects outside the mount require separate instrumentation.
- A timeout can leave work running on the server. Tear down the isolated environment after the check. Never point the bundled fixture at production data.
- The repository workflow verifies the demo. Connecting a company's server and making this a required deployment check are separate integration steps.
