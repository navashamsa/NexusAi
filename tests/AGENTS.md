# NEXUS AI – Development Instructions

## Project identity

- Project: NEXUS AI
- Full name: Autonomous Enterprise Operations Platform
- Owner: Navas
- Competition: Dubai Create AI Agents Championship
- Category: Best Business AI Agent

## Mandatory context

Before performing any development activity, read:

- docs/NEXUS_AI_Master_Project_Tracker.txt
- README.md
- Existing source code and relevant automated tests
- Recent Git commit history

Use the actual repository state to verify project progress.

## Project objective

Develop an autonomous enterprise operations platform capable of detecting operational failures, investigating root causes, recommending and executing controlled recovery actions, validating recovery and maintaining an auditable incident lifecycle.

## Mandatory architecture constraints

- Do not introduce UiPath dependencies.
- Do not introduce Docker dependencies.
- Support standalone execution on Windows.
- Maintain a modular Python FastAPI backend.
- Use React for the frontend.
- Implement multi-agent orchestration using LangGraph as planned.
- Support deterministic demo mode without a paid API key.
- Support real LLM-powered investigation in AI mode.
- Never hardcode API keys or credentials.
- Recovery actions must be governed by explicit policies.
- High-risk actions must require human approval.
- Maintain backward compatibility with existing API endpoints where possible.

## Development sequence

1. Environment and project setup – Completed.
2. FastAPI backend – Completed.
3. Enterprise Simulator – Completed.
4. Failure Injection Engine – Completed.
5. Monitoring Agent – Completed.
6. Investigation Agent – Next.
7. Recovery Agent.
8. Validation Agent.
9. Multi-agent orchestration.
10. Governance and human approval.
11. Database persistence and audit trail.
12. RAG knowledge base.
13. React frontend dashboard.
14. End-to-end testing.
15. Competition deployment.

Do not change the agreed development sequence without explicit user approval. Develop the agents before the frontend.

## Current verified baseline

- Completed milestone: Step 10 – Monitoring Agent.
- Latest confirmed code commit: 924d8ef.
- Branch: main.
- Automated tests: 30 passed.
- Existing warning: Starlette HTTPX deprecation warning.
- Next milestone: Step 11 – Investigation Agent.

Verify whether this baseline has changed before starting work.

## Development workflow

For every milestone:

1. Inspect existing implementation.
2. Explain the proposed implementation plan.
3. Identify affected files.
4. Obtain approval before major architectural changes.
5. Implement the approved functionality.
6. Add automated tests.
7. Execute the complete regression test suite.
8. Fix any failures introduced by the implementation.
9. Update the master project tracker.
10. Review Git changes.
11. Commit and push after user approval.
12. Report implementation results.

## Testing requirements

Use the existing Python virtual environment.

Run regression tests using:

python -m pytest -v

Do not remove or weaken existing test assertions merely to achieve passing tests.

## Project tracker maintenance

Always update:

docs/NEXUS_AI_Master_Project_Tracker.txt

After each completed milestone, record:

- Date and tracker version.
- Completed milestone.
- New files.
- Modified files.
- Implemented functionality.
- New or modified API endpoints.
- Architecture decisions.
- Dependencies introduced.
- Test execution results.
- Known defects and limitations.
- Git commit information when available.
- Next development milestone.

Preserve previous change history.

## GitHub workflow

Repository: https://github.com/navashamsa/NexusAi.git

Branch: main

Review git status and staged changes before committing.

Never force push, rewrite commit history, delete branches or discard user changes without explicit approval.

## Reporting requirements

At the end of each development activity, provide:

- Implementation summary.
- Files created and modified.
- Test results.
- Git status.
- Project tracker update status.
- Known blockers.
- Technical limitations.
- Decisions made without explicit user guidance.
- Recommended next step.

Do not claim that tests passed, files were updated or commits were pushed unless verified through actual execution.

## Development boundaries

Work on one milestone at a time.

Do not implement future milestones prematurely.

Do not redesign working functionality without justification and approval.

Preserve the original NEXUS AI vision and competition objectives.