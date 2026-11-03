import "./StorageExperience.css";
import "./StorageCommandCenter.css";
import { useEffect, useRef, useState } from "react";
import { Button, InlineNotification, Select, SelectItem } from "@carbon/react";
import { APIClient, APIError, hasStorageOperatorKey, setStorageOperatorKey } from "../api";
import { asAPIError, SREProblem, SRETime, useRead } from "./shared";
import { STORAGE_FAILURES, type RecoveryOutcome, type StorageFailure } from "./storage";


function friendlyFailure(value: string): string {
  const labels: Record<string, string> = {
    CAPACITY: "Storage capacity problem",
    INTEGRITY: "Backup integrity problem",
    AUTHENTICATION: "Backup authentication problem",
  };
  return labels[value] ?? value.replaceAll("_", " ").toLowerCase();
}

function friendlyIncidentState(value: string): string {
  const labels: Record<string, string> = {
    DETECTED: "Needs investigation",
    RECOVERY_VERIFIED: "Recovery verified",
    ESCALATION_REQUIRED: "Escalation required",
    REMEDIATING: "Recovery in progress",
  };
  return labels[value] ?? value.replaceAll("_", " ").toLowerCase();
}

export function StorageProtection({ client, refresh, incidentsOnly = false, initialIncidentId, onOpenIncident }: {
  client: APIClient; refresh: number; incidentsOnly?: boolean;
  initialIncidentId?: string; onOpenIncident?: (id: string) => void;
}) {
  const inFlight = useRef(false);
  const [revision, setRevision] = useState(0);
  const [selected, setSelected] = useState(initialIncidentId ?? "");
  const [nodePanelOpen, setNodePanelOpen] = useState(false);
  const [scenario, setScenario] = useState<StorageFailure>("CAPACITY");
  const [node, setNode] = useState("sim-storage-01");
  const [outcome, setOutcome] = useState<RecoveryOutcome>("SUCCESS");
  const [busy, setBusy] = useState(false);
  const [operatorUnlocked, setOperatorUnlocked] = useState(hasStorageOperatorKey());
  const [operatorInput, setOperatorInput] = useState("");
  const [problem, setProblem] = useState<APIError>();
  const [pending, setPending] = useState<{ key: string; signature: string }>();
  const overview = useRead(() => client.storageOverview(), [client, refresh, revision]);
  const detail = useRead(
    () => selected ? client.storageIncident(selected) : Promise.resolve(undefined),
    [client, refresh, revision, selected],
  );
  const data = overview.data?.data;
  const detailValue = detail.data?.data;
  const evidence = detailValue?.incident.id === selected ? detailValue : undefined;
  const displayedIncidents = data ? [...data.active_incident_records, ...data.incidents]
    .filter((item, index, records) => records.findIndex(record => record.id === item.id) === index)
    .sort((a, b) => {
      const priority = (state: string) =>
        state === "RECOVERY_VERIFIED" ? 2 :
        state === "ESCALATION_REQUIRED" ? 1 : 0;
      return priority(a.state) - priority(b.state);
    }) : [];

  useEffect(() => {
    if (!incidentsOnly || !displayedIncidents.length) return;
    if (!selected && !initialIncidentId) {
      setSelected(displayedIncidents[0].id);
    }
  }, [incidentsOnly, selected, initialIncidentId, overview.data, revision]);

  const controls = data?.local_controls_enabled === true || operatorUnlocked;

  // INFRASIGHT_NODE_INCIDENT_GUARD_V1
  const activeByNode = new Map(
    (data?.active_incident_records ?? []).map(item => [item.node_id, item])
  );

  const availableNodes = (data?.nodes ?? []).filter(
    item => !activeByNode.has(item.id)
  );

  const selectedNodeRecord = data?.nodes.find(item => item.node_key === node);
  const selectedNodeIncident = selectedNodeRecord
    ? activeByNode.get(selectedNodeRecord.id)
    : undefined;

  const allNodesOccupied = Boolean(
    data && data.nodes.length > 0 && availableNodes.length === 0
  );

  const canCreateFailure = Boolean(
    controls &&
    data &&
    data.nodes.length > 0 &&
    !busy &&
    !overview.loading &&
    !selectedNodeIncident &&
    selectedNodeRecord
  );

  useEffect(() => {
    if (incidentsOnly || !data || busy || !availableNodes.length) return;

    const currentNode = data.nodes.find(item => item.node_key === node);
    if (!currentNode || activeByNode.has(currentNode.id)) {
      setNode(availableNodes[0].node_key);
    }
  }, [incidentsOnly, overview.data, node, busy]);

  const incidentCenterUrl = "#/incidents";
  const incidentUrl = (id: string) => "#/incidents/storage/" + encodeURIComponent(id);
  function openIncident(id: string) {
    if (onOpenIncident) onOpenIncident(id);
    else window.location.hash = incidentUrl(id);
  }

  async function act(action: "inject" | "remediate") {
    if (
      inFlight.current ||
      !controls ||
      (action === "inject" && !canCreateFailure) ||
      (action === "remediate" &&
        (!evidence || evidence.recovery_evidence_status === "INCONSISTENT" || evidence.incident.state === "RECOVERY_VERIFIED"))
    ) return;
    inFlight.current = true;
    // Retain the key for an ambiguous network failure; edits create a new operation.
    const signature = action === "inject" ? [action, node, scenario, outcome].join(":") : action + selected;
    const key = pending?.signature === signature ? pending.key : crypto.randomUUID();
    setPending({ signature, key });
    setBusy(true); setProblem(undefined);
    try {
      if (action === "inject") {
        const result = await client.storageScenario({
          node_key: node, failure_category: scenario, recovery_outcome: outcome, idempotency_key: key,
        });
        setSelected(result.data.incident.id);
        openIncident(result.data.incident.id);
      } else {
        await client.storageRemediate(selected, key);
      }
      setPending(undefined);
      setRevision(value => value + 1);
    } catch (error) {
      setProblem(asAPIError(error));
      // Always reload recorded facts; a lost response can follow a successful commit.
      setRevision(value => value + 1);
    } finally { inFlight.current = false; setBusy(false); }
  }


  const healthyCount = data?.nodes.filter(item => item.health === "HEALTHY").length ?? 0;
  const problemCount = (data?.nodes.length ?? 0) - healthyCount;

  const explainFailure = (category: string) => {
    switch (category) {
      case "CAPACITY":
        return "The backup could not complete because of a storage capacity problem.";
      case "INTEGRITY":
        return "The backup failed an integrity check. Its contents could not be confirmed as valid.";
      case "AUTHENTICATION":
        return "The backup could not complete because the required access check failed.";
      default:
        return "The backup job reported a problem that needs investigation.";
    }
  };

  const selectedNode = evidence?.node.node_key ?? "";
  const verified = evidence?.recovery_verified === true &&
    evidence?.recovery_evidence_status !== "INCONSISTENT";
  const inconsistent = evidence?.recovery_evidence_status === "INCONSISTENT";
  const escalated = evidence?.incident.state === "ESCALATION_REQUIRED";
  const canRecover = Boolean(
    controls && evidence && !busy && !detail.loading && !inconsistent &&
    evidence.incident.attempt_count < 3 &&
    evidence.incident.state !== "RECOVERY_VERIFIED"
  );

  return (
    <section className="sx-root" aria-label={incidentsOnly ? "Incident Workspace" : "Storage Control Room"}>
      <div className="sx-toolbar">
        <div className="sx-toolbar-label">
          <span className="sx-live-indicator" />
          SIMULATED STORAGE OPERATIONS
        </div>
        <button
          type="button"
          className="sx-refresh"
          disabled={busy || overview.loading}
          onClick={() => setRevision(value => value + 1)}
        >
          Refresh data
        </button>
      </div>

      {data && !data.local_controls_enabled && (
        <div className="sx-panel" aria-label="Operator access">
          <div className="sx-mini-heading">OPERATOR ACCESS</div>
          <h3>{operatorUnlocked ? "Simulation controls unlocked" : "Unlock cloud simulation"}</h3>
          <p>
            {operatorUnlocked
              ? "Admin authorization will be checked by the backend for every simulation action."
              : "Enter your existing Render API_ADMIN_KEY to enable incident creation and recovery."}
          </p>
          {!operatorUnlocked ? (
            <form onSubmit={event => {
              event.preventDefault();
              if (!operatorInput.trim()) return;
              setStorageOperatorKey(operatorInput);
              setOperatorInput("");
              setOperatorUnlocked(true);
            }}>
              <label htmlFor="sx-operator-key">Operator admin key</label>
              <input
                id="sx-operator-key"
                type="password"
                autoComplete="off"
                spellCheck={false}
                value={operatorInput}
                onChange={event => setOperatorInput(event.target.value)}
                style={{
                  display: "block",
                  width: "100%",
                  maxWidth: 420,
                  padding: 12,
                  marginTop: 8,
                  marginBottom: 12
                }}
              />
              <Button type="submit" disabled={!operatorInput.trim()}>
                Unlock simulation controls
              </Button>
            </form>
          ) : (
            <Button kind="secondary" disabled={busy} onClick={() => {
              setStorageOperatorKey("");
              setOperatorInput("");
              setOperatorUnlocked(false);
            }}>
              Lock simulation controls
            </Button>
          )}
        </div>
      )}
      {overview.loading && <div className="sx-loading">Loading storage information...</div>}

      {overview.error && (
        <div className="sx-panel">
          <SREProblem error={overview.error} title="Storage information unavailable" />
          <Button kind="secondary" onClick={() => setRevision(value => value + 1)}>
            Try again
          </Button>
        </div>
      )}

      {data && !incidentsOnly && (
        <>
          <div className="sx-hero">
            <div className="sx-eyebrow">LIVE OPERATIONS / SIMULATED ENVIRONMENT</div>
            <h1>Storage Control Room</h1>
            <p>See what is working, find problems, and test how the system responds to a failed backup.</p>
            <div className="sx-hero-status">
              <span className={"sx-dot " + (problemCount ? "sx-dot-red" : "sx-dot-green")} />
              {problemCount
                ? `${problemCount} storage system${problemCount === 1 ? "" : "s"} need attention`
                : "All reported storage systems are healthy"}
            </div>
          </div>

          <div className="sx-stats">
            <div className="sx-stat">
              <span>Storage systems</span>
              <strong>{data.nodes.length}</strong>
              <small>Systems in this simulation</small>
            </div>
            <div className="sx-stat">
              <span>Healthy systems</span>
              <strong className="sx-green">{healthyCount}</strong>
              <small>Healthy at last check</small>
            </div>
            <div className="sx-stat">
              <span>Failed backups</span>
              <strong className="sx-red">{data.failed_jobs}</strong>
              <small>All recorded simulated failures</small>
            </div>
            <div className="sx-stat">
              <span>Active incidents</span>
              <strong>{data.active_incidents}</strong>
              <small>Problems still requiring attention</small>
            </div>
          </div>

          <div className="sx-section-heading">
            <div>
              <span className="sx-kicker">01 / MONITOR</span>
              <h2>Your storage systems</h2>
              <p>Each card shows the most recently recorded health of one simulated system.</p>
            </div>
            <a className="sx-text-link" href="http://localhost:3000/d/infrasight-storage"
              target="_blank" rel="noopener noreferrer">
              View Grafana monitoring ?
            </a>
          </div>

          <div className="sx-nodes">
            {data.nodes.map((item, index) => (
              <article className="sx-node" key={item.id}>
                <div className="sx-node-top">
                  <div className="sx-node-icon">?</div>
                  <span className={"sx-pill " +
                    (activeByNode.has(item.id) ? "sx-pill-bad" :
                      item.health === "HEALTHY" ? "sx-pill-good" : "sx-pill-warn")}>
                    {activeByNode.has(item.id)
                      ? "Active incident"
                      : item.health === "HEALTHY"
                      ? "Healthy"
                      : "Needs attention"}
                  </span>
                </div>
                <span className="sx-muted">STORAGE SYSTEM {String(index + 1).padStart(2, "0")}</span>
                <h3>{item.node_key}</h3>
                <p>{item.health === "HEALTHY"
                  ? "No problem was reported in the last saved health check."
                  : "The last saved health check reported a problem. Investigate the related backup incident."}</p>
                {activeByNode.has(item.id) && (
                  <button type="button" className="sx-node-incident-link sx-action-link"
                    onClick={() => openIncident(activeByNode.get(item.id)!.id)}>
                    Investigate exact incident
                  </button>
                )}
                <button type="button" className="sx-inspect-button"
                  aria-pressed={nodePanelOpen && node === item.node_key}
                  onClick={() => { setNode(item.node_key); setNodePanelOpen(true); }}>
                  {nodePanelOpen && node === item.node_key ? "Selected node" : "Inspect node"}
                </button>
                <details className="sx-details">
                  <summary>View technical health details</summary>
                  <div className="sx-detail-body">
                    <p>Last observed: <SRETime value={item.observed_at} /></p>
                    {Object.entries(item.observation)
                      .filter(([key]) => key !== "simulated")
                      .map(([key, value]) => (
                        <p key={key}><strong>{key.replaceAll("_", " ")}:</strong> {String(value)}</p>
                      ))}
                  </div>
                </details>
              </article>
            ))}
          </div>

          {nodePanelOpen && selectedNodeRecord && (
            <section className="sx-command-panel" aria-label="Selected storage node details">
              <div className="sx-mini-heading">02 / SELECTED NODE · ACTION CENTER</div>
              <h2>{selectedNodeRecord.node_key}</h2>
              <p>Last recorded health: <strong>{selectedNodeRecord.health}</strong> · Last observed: <SRETime value={selectedNodeRecord.observed_at} /></p>
              {selectedNodeIncident ? (
                <>
                  <p>This node already has an active incident. A second independent failure cannot be created here.</p>
                  <Button onClick={() => openIncident(selectedNodeIncident.id)}>Investigate existing incident</Button>
                </>
              ) : controls ? (
                <>
                  <p>No active incident is recorded for this node. You can configure a controlled failure scenario.</p>
                  <Button onClick={() => document.getElementById("sx-scenario-form")?.scrollIntoView({ behavior: "smooth", block: "start" })}>Configure failure scenario</Button>
                </>
              ) : <p>Simulation controls are disabled on this backend. Investigation remains read-only.</p>}
            </section>
          )}

          <div className="sx-section-heading sx-section-spaced">
            <div>
              <span className="sx-kicker">03 / TEST</span>
              <h2>Simulate a backup failure</h2>
              <p>Create a safe test problem. No real customer storage is connected.</p>
            </div>
          </div>

          <div className="sx-simulator" id="sx-scenario-form">
            <div className="sx-simulator-main">
              <div className="sx-mini-heading">SET UP YOUR TEST</div>
              <h3>What should go wrong?</h3>
              <p className="sx-muted">Choose a storage system and the type of backup failure you want to demonstrate.</p>

              {controls ? (
                <>
                  <div className="sx-fields">
                    <Select
                      id="sx-node"
                      labelText="1. Storage system"
                      value={node}
                      disabled={busy}
                      onChange={event => { setNode(event.target.value); setNodePanelOpen(true); }}
                    >
                      {data.nodes.map(item => (
                        <SelectItem
                          key={item.node_key}
                          value={item.node_key}
                          text={
                            item.node_key +
                            (activeByNode.has(item.id)
                              ? " ? Active incident"
                              : " ? Available")
                          }
                        />
                      ))}
                    </Select>

                    <Select id="sx-failure" labelText="2. What fails?" value={scenario}
                      disabled={busy} onChange={event => setScenario(event.target.value as StorageFailure)}>
                      {STORAGE_FAILURES.map(value => (
                        <SelectItem key={value} value={value} text={friendlyFailure(value)} />
                      ))}
                    </Select>

                    <Select id="sx-outcome" labelText="3. Expected recovery result" value={outcome}
                      disabled={busy} onChange={event => setOutcome(event.target.value as RecoveryOutcome)}>
                      <SelectItem value="SUCCESS" text="Recovery will succeed" />
                      <SelectItem value="ACTION_FAILURE" text="Recovery action will fail" />
                      <SelectItem value="VERIFICATION_FAILURE" text="Recovery check will fail" />
                    </Select>
                  </div>

                  {selectedNodeIncident && (
                    <div className="sx-occupied-warning" role="status">
                      <strong>This storage system already has an active incident</strong>
                      <p>
                        {node} has an unresolved backup problem.
                        Investigate or recover the existing incident before
                        creating a new independent failure on this system.
                      </p>
                      <button type="button" className="sx-investigate-link sx-action-link"
                        onClick={() => openIncident(selectedNodeIncident.id)}>
                        Investigate exact incident
                      </button>
                    </div>
                  )}

                  {allNodesOccupied && (
                    <div className="sx-all-occupied" role="status">
                      <strong>All storage systems have active incidents</strong>
                      <p>
                        No storage system is currently available for a new
                        independent test failure. Open Incident Center and
                        recover an existing incident first.
                      </p>
                      <a href={incidentCenterUrl} className="sx-investigate-link">
                        Open Incident Center ?
                      </a>
                    </div>
                  )}

                  <Button
                    disabled={!canCreateFailure}
                    onClick={() => void act("inject")}
                  >
                    {busy
                      ? "Creating test failure..."
                      : allNodesOccupied
                      ? "No available storage systems"
                      : selectedNodeIncident
                      ? "Storage system has an active incident"
                      : "Create test backup failure"}
                  </Button>

                  <p className="sx-footnote">
                    New independent failures require an available storage
                    system. The backend checks for conflicts again when
                    the request is submitted.
                  </p>
                </>
              ) : (
                <p>Simulation controls are not enabled on this backend.</p>
              )}
            </div>

            <aside className="sx-simulator-aside">
              <div className="sx-mini-heading">WHAT HAPPENS NEXT?</div>
              <div className="sx-flow-step"><b>1</b><div><strong>Backup fails</strong><span>The system records the simulated failure.</span></div></div>
              <div className="sx-flow-step"><b>2</b><div><strong>Incident is created</strong><span>The problem is saved for investigation.</span></div></div>
              <div className="sx-flow-step"><b>3</b><div><strong>Recovery is tested</strong><span>Open Incident Center to follow the runbook.</span></div></div>
              <a href="#/incidents" className="sx-next-link">Open storage incident queue</a>
            </aside>
          </div>

          <details className="sx-details sx-bottom-details">
            <summary>Advanced: Backup job records</summary>
            <div className="sx-detail-body">
              {data.jobs.map(job => (
                <p key={job.id}>
                  <strong>{job.status}</strong> ? {job.failure_category ?? "No failure"} ?
                  <SRETime value={job.updated_at} />
                </p>
              ))}
            </div>
          </details>
        </>
      )}

      {data && incidentsOnly && (
        <>
          <div className="sx-hero">
            <div className="sx-eyebrow">INCIDENT RESPONSE / SIMULATED ENVIRONMENT</div>
            <h1>Incident Workspace</h1>
            <p>Understand what failed, follow the recovery steps, and check whether the backup problem was fixed.</p>
          </div>

          <div className="sx-progress">
            {[
              ["01", "Detect", "Record the failure"],
              ["02", "Investigate", "Find the reason"],
              ["03", "Recover", "Follow the runbook"],
              ["04", "Verify", "Check the result"]
            ].map(([number, title, description]) => (
              <div className="sx-progress-item" key={number}>
                <span>{number}</span>
                <div><strong>{title}</strong><small>{description}</small></div>
              </div>
            ))}
          </div>

          <div className="sx-section-heading">
            <div>
              <span className="sx-kicker">SELECT AN INCIDENT</span>
              <h2>Backup problems</h2>
              <p>Problems needing action appear first. Select an incident to investigate it.</p>
            </div>
            <span className="sx-count">{displayedIncidents.length} recorded</span>
          </div>

          {!displayedIncidents.length && (
            <div className="sx-panel">
              <h3>No storage incidents recorded</h3>
              <p>Create a test backup failure in Live Operations to start.</p>
              <a href="#/operations" className="sx-text-link">Open Live Operations ?</a>
            </div>
          )}

          <div className="sx-incident-layout">
            <div className="sx-incident-list">
              {displayedIncidents.map((item, index) => (
                <button key={item.id} type="button" disabled={busy}
                  className={"sx-incident-card " + (selected === item.id ? "sx-selected" : "")}
                  aria-pressed={selected === item.id}
                  onClick={() => { setSelected(item.id); setProblem(undefined); if (onOpenIncident) onOpenIncident(item.id); }}>
                  <div className="sx-incident-card-top">
                    <span>INCIDENT {String(index + 1).padStart(2, "0")}</span>
                    <span className={"sx-pill " +
                      (item.state === "RECOVERY_VERIFIED" ? "sx-pill-good" :
                        item.state === "ESCALATION_REQUIRED" ? "sx-pill-bad" : "sx-pill-warn")}>
                      {friendlyIncidentState(item.state)}
                    </span>
                  </div>
                  <strong>{friendlyFailure(item.failure_category)}</strong>
                  <span className="sx-card-footer">{selected === item.id ? "Currently selected" : "View this incident ?"}</span>
                </button>
              ))}
            </div>

            <div className="sx-investigation">
              {detail.loading && selected && <div className="sx-panel">Loading incident details...</div>}
              {detail.error && <SREProblem error={detail.error} title="Could not load incident details" />}

              {evidence && (
                <>
                  <div className="sx-panel sx-problem-panel">
                    <div className="sx-mini-heading">WHAT HAPPENED?</div>
                    <h2>{friendlyFailure(evidence.incident.failure_category)}</h2>
                    <p className="sx-lead">{explainFailure(evidence.incident.failure_category)}</p>
                    <div className="sx-info-row">
                      <div><span>Storage system</span><strong>{selectedNode}</strong></div>
                      <div><span>Matching failures</span><strong>{evidence.incident.occurrences}</strong></div>
                      <div><span>Recovery attempts</span><strong>{evidence.incident.attempt_count} / 3</strong></div>
                    </div>
                  </div>

                  <div className="sx-panel">
                    <div className="sx-mini-heading">STEP 4 / VERIFY THE RESULT</div>
                    <div className={"sx-result " +
                      (verified ? "sx-result-good" : escalated || inconsistent ? "sx-result-bad" : "sx-result-pending")}>
                      <span className="sx-result-symbol">{verified ? "?" : escalated || inconsistent ? "!" : "?"}</span>
                      <div>
                        <h3>{inconsistent ? "Recovery evidence needs review" :
                          verified ? "Recovery verified" :
                          escalated ? "Escalation required" : "Recovery not yet verified"}</h3>
                        <p>{inconsistent
                          ? "The recorded recovery information is inconsistent. Do not treat this backup as recovered."
                          : verified
                          ? "The saved verification checks confirm that the simulated recovery succeeded."
                          : escalated
                          ? "The recovery process did not meet the required checks. Further investigation is needed."
                          : "The backup problem has been detected. Follow the recovery steps below."}</p>
                      </div>
                    </div>
                  </div>

                  <div className="sx-panel">
                    <div className="sx-mini-heading">STEP 3 / FOLLOW THE RECOVERY RUNBOOK</div>
                    <h2>How do we try to fix it?</h2>
                    <p className="sx-lead">{evidence.runbook.title}</p>

                    <ol className="sx-runbook">
                      {evidence.runbook.steps.map((step, index) => (
                        <li key={index}>
                          <span>{index + 1}</span>
                          <p>{step}</p>
                        </li>
                      ))}
                    </ol>

                    <div className="sx-verification">
                      <strong>How do we know recovery worked?</strong>
                      <p>Recovery is considered verified only when the recorded checks pass.</p>

                      <div className="sx-check-list">
                        {evidence.attempts.length === 0 ? (
                          <p className="sx-muted">No recovery checks have run yet.</p>
                        ) : (
                          <>
                            <p className="sx-check-caption">
                              Results from the most recent recorded recovery attempt
                            </p>
                            {Object.entries(
                              evidence.attempts[evidence.attempts.length - 1].evidence.checks
                            ).map(([name, passed]) => (
                              <div className="sx-check" key={name}>
                                <span>{name.replaceAll("_", " ")}</span>
                                <span className={passed ? "sx-check-pass" : "sx-check-fail"}>
                                  {passed ? "PASS" : "FAIL"}
                                </span>
                              </div>
                            ))}
                          </>
                        )}
                      </div>

                      <details className="sx-details">
                        <summary>View required verification checks</summary>
                        <ul>
                          {evidence.runbook.verification.map(check => (
                            <li key={check}>{check}</li>
                          ))}
                        </ul>
                      </details>
                    </div>

                    {controls && (
                      <div className="sx-action-area">
                        <Button disabled={!canRecover}
                          onClick={() => void act("remediate")}>
                          {busy ? "Running recovery..." : "Run simulated recovery"}
                        </Button>
                        {!canRecover && (
                          <p className="sx-muted">
                            {verified ? "Recovery has already been verified." :
                              evidence.incident.attempt_count >= 3
                              ? "The maximum number of recovery attempts has been reached."
                              : "Recovery is not currently available."}
                          </p>
                        )}
                      </div>
                    )}

                    {escalated && (
                      <div className="sx-escalation">
                        <strong>Escalation guidance</strong>
                        <p>{evidence.runbook.escalation}</p>
                      </div>
                    )}
                  </div>

                  <details className="sx-details sx-bottom-details">
                    <summary>Advanced: Technical evidence, incident history and audit records</summary>
                    <div className="sx-detail-body">
                      <p><strong>Incident ID:</strong> <code>{evidence.incident.id}</code></p>
                      <p><strong>Backup job:</strong> <code>{evidence.detection_job.id}</code></p>
                      <p><strong>Recovery evidence status:</strong> {evidence.recovery_evidence_status}</p>
                      <h4>Detection evidence</h4>
                      <pre className="sx-json">{JSON.stringify(evidence.detection_job.evidence, null, 2)}</pre>
                      <h4>Recovery attempts</h4>
                      {evidence.attempts.map(attempt => (
                        <div key={attempt.id} className="sx-audit-item">
                          <strong>Attempt {attempt.number} ? {attempt.status}</strong>
                          <p>Action applied: {String(attempt.action_applied)}</p>
                          <p>Recovery verified: {String(attempt.recovery_verified)}</p>
                          {Object.entries(attempt.evidence.checks).map(([key, value]) => (
                            <p key={key}>{key.replaceAll("_", " ")}: {value ? "PASS" : "FAIL"}</p>
                          ))}
                        </div>
                      ))}
                      <h4>Incident timeline</h4>
                      {evidence.events.map(event => (
                        <p key={event.id}>{event.event_name.replaceAll("_", " ")} ?
                          <SRETime value={event.created_at} /></p>
                      ))}
                    </div>
                  </details>
                </>
              )}
            </div>
          </div>
        </>
      )}

      {data && (
        <p className="sx-disclaimer">
          Demo data ? Last snapshot <SRETime value={data.observed_at} /> ?
          Historical simulated observations, not live enterprise storage telemetry.
        </p>
      )}

      {problem && (
        <InlineNotification kind="error" hideCloseButton
          title="The operation could not be completed"
          subtitle={problem.status === 409
            ? "Another active operation conflicts with this request. Review the latest incident state."
            : problem.status === 429
            ? "A retry or simulation limit was reached. Review the incident history."
            : (problem.status === 401 ? "The operator admin key was rejected. Check the key in Render and unlock again." : "Check the backend connection and operator permissions.")}
        />
      )}
    </section>
  );
}
