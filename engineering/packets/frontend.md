# F-01 Workspace UI

task_id: F-01
department: Product experience
objective: Deliver the original responsive decision workspace using the same-origin run API.
reason_for_task: A real dossier needs inspectable decision gates, source origins and recovery controls.
priority: P0
assigned_worker: workspace_ui
dependencies: Dissentra API and actual run artifacts
authoritative_documents: engineering/contracts.md, ../01-Dissentra-Product-Requirements.md, ../02-Dissentra-System-Architecture.md, ../05-Dissentra-Verification-and-Acceptance.md
relevant_sections: Product 3, 5 and 6; acceptance T31, T32 and T35
owned_files: dissentra/web, engineering/handoffs/frontend.md
read_only_files: engineering/contracts.md
required_interfaces: same-origin /v1/ routes, /static/ assets
deliverables: investigation history, creation, timeline, council, evidence, decision, connections and evaluation
acceptance_criteria: interactive desktop and mobile, safe source rendering, real API state and explicit empties
verification_commands: Node syntax, Playwright desktop and mobile against API
security_constraints: no credentials, DOM text nodes, same-origin only, bounded upload preview
time_budget: 20 minutes to first connected implementation
inference_budget: native worker session only
stop_conditions: no writes outside owned paths, escalate contract mismatch
handoff_requirements: list tests, limits and evidence

Design. Parchment white #f5f6fa, ink #20263d, slate #171a2d, cobalt #322eac, lilac #b7aeff and blue-violet accent #5a50df. Georgia editorial titles and Windows Segoe UI controls and body. The workspace uses a narrow anchored navigation rail, cobalt opening panel with three evidence trajectories, and a compact file register. Investigations exchange the opening panel for an inspectable stage rail and artifact surface. Pair evidence on demand with the source passage rather than relying on descriptive dashboard cards.
