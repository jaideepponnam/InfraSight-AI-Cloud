import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { APIClient, APIError } from "../api";
import { StorageProtection } from "../sre/StorageProtection";
import { isStorageDetail, isStorageOverview } from "../sre/storageContracts";
import { envelope } from "./sre.fixtures";
import { storageOverview, storageDetected, storageRecovered, storageFinal, storageEscalated } from "./storage.fixtures";

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });
function reads(local = true) {
  vi.spyOn(APIClient.prototype, "storageOverview").mockResolvedValue(envelope({
    ...storageOverview, local_controls_enabled: local,
  }));
  return vi.spyOn(APIClient.prototype, "storageIncident").mockResolvedValue(envelope(storageDetected));
}

describe("Storage Protection interview workflow", () => {
  it("explains a disabled optional feature without showing execution controls", async () => {
    vi.spyOn(APIClient.prototype, "storageOverview").mockRejectedValue(new APIError(503, undefined, "STORAGE_SIMULATION_DISABLED"));
    render(<StorageProtection client={new APIClient()} refresh={0} />);
    expect(await screen.findByText("Storage information unavailable")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Create test backup failure" })).not.toBeInTheDocument();
  });
  it("keeps read-only storage evidence useful without local controls", async () => {
    reads(false);
    const view = render(<StorageProtection client={new APIClient()} refresh={0} />);
    await screen.findByText("Simulation controls are not enabled on this backend.");
    expect(screen.getByRole("heading", { name: "Storage Control Room" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Create test backup failure" })).not.toBeInTheDocument();
    view.rerender(<StorageProtection client={new APIClient()} refresh={0} incidentsOnly initialIncidentId={storageDetected.incident.id} />);
    expect(screen.queryByRole("button", { name: "Run simulated recovery" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Run simulated recovery" })).not.toBeInTheDocument();
  });
  it("shows the six investigation answers and verifies recovery only after explicit remediation", async () => {
    const detail = reads();
    const inject = vi.spyOn(APIClient.prototype, "storageScenario").mockResolvedValue(envelope({ incident: storageDetected.incident }));
    const remediate = vi.spyOn(APIClient.prototype, "storageRemediate").mockImplementation(async () => {
      detail.mockResolvedValue(envelope(storageRecovered));
      vi.mocked(APIClient.prototype.storageOverview).mockResolvedValue(envelope(storageFinal));
      return envelope({});
    });
    const client = new APIClient();
    const view = render(<StorageProtection client={client} refresh={0} />);
    const create = await screen.findByRole("button", { name: "Create test backup failure" });
    expect(create).toBeEnabled();
    await userEvent.click(create);
    await waitFor(() => expect(inject).toHaveBeenCalledWith(expect.objectContaining({
      failure_category: "CAPACITY", recovery_outcome: "SUCCESS", idempotency_key: expect.any(String),
    })));
    expect(remediate).not.toHaveBeenCalled();
    view.rerender(<StorageProtection client={client} refresh={0} incidentsOnly initialIncidentId={storageDetected.incident.id} />);
    await screen.findByText("Recovery not yet verified");
    expect(screen.getByRole("heading", { name: "How do we try to fix it?" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Run simulated recovery" }));
    await waitFor(() => expect(remediate).toHaveBeenCalledTimes(1));
    expect(screen.getAllByText("Recovery verified").length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: "Run simulated recovery" })).toBeDisabled();
  });
  it("makes failure scenario and recovery outcome explicit choices", async () => {
    reads();
    const inject = vi.spyOn(APIClient.prototype, "storageScenario").mockResolvedValue(envelope({ incident: storageDetected.incident }));
    const remediate = vi.spyOn(APIClient.prototype, "storageRemediate");
    render(<StorageProtection client={new APIClient()} refresh={0} />);
    await userEvent.selectOptions(await screen.findByLabelText("2. What fails?"), "INTEGRITY");
    await userEvent.selectOptions(screen.getByLabelText("3. Expected recovery result"), "VERIFICATION_FAILURE");
    await userEvent.selectOptions(screen.getByLabelText("1. Storage system"), "sim-storage-02");
    await userEvent.click(screen.getByRole("button", { name: "Create test backup failure" }));
    expect(inject).toHaveBeenCalledWith(expect.objectContaining({
      node_key: "sim-storage-02", failure_category: "INTEGRITY", recovery_outcome: "VERIFICATION_FAILURE",
    }));
    expect(remediate).not.toHaveBeenCalled();
  });
  it("shows failed verification and escalation with further retries disabled", async () => {
    reads();
    vi.mocked(APIClient.prototype.storageOverview).mockResolvedValue(envelope({
      ...storageOverview, incidents: [storageEscalated.incident],
    }));
    vi.mocked(APIClient.prototype.storageIncident).mockResolvedValue(envelope(storageEscalated));
    render(<StorageProtection client={new APIClient()} refresh={0} incidentsOnly initialIncidentId={storageEscalated.incident.id} />);
    await screen.findByRole("heading", { name: "Backup integrity problem" });
    expect(screen.getByRole("button", { name: "Run simulated recovery" })).toBeDisabled();
    expect(screen.getAllByText("Escalation required").length).toBeGreaterThan(0);
    expect(screen.queryByText("Recovery verified")).not.toBeInTheDocument();
    expect(screen.getByText("3 / 3")).toBeInTheDocument();
  });
  it("reuses the operation key after an ambiguous response and never triggers automatic recovery", async () => {
    reads();
    const inject = vi.spyOn(APIClient.prototype, "storageScenario")
      .mockRejectedValueOnce(new APIError(504))
      .mockResolvedValueOnce(envelope({ incident: storageDetected.incident }));
    const remediate = vi.spyOn(APIClient.prototype, "storageRemediate");
    render(<StorageProtection client={new APIClient()} refresh={0} />);
    await userEvent.click(await screen.findByRole("button", { name: "Create test backup failure" }));
    await screen.findByText("The operation could not be completed");
    const retry = await screen.findByRole("button", { name: "Create test backup failure" });
    await waitFor(() => expect(retry).toBeEnabled());
    await userEvent.click(retry);
    await waitFor(() => expect(inject).toHaveBeenCalledTimes(2));
    expect(inject.mock.calls[0][0].idempotency_key).toBe(inject.mock.calls[1][0].idempotency_key);
    expect(remediate).not.toHaveBeenCalled();
  });
});

describe("Storage API contracts", () => {
  it("validates actual serialized service snapshots and rejects unsupported recovery claims", () => {
    expect(isStorageOverview(storageOverview)).toBe(true);
    expect(isStorageDetail(storageDetected)).toBe(true);
    expect(isStorageDetail(storageRecovered)).toBe(true);
    expect(isStorageDetail(storageEscalated)).toBe(true);
    expect(isStorageDetail({ ...storageDetected, recovery_verified: true })).toBe(false);
    expect(isStorageOverview({ ...storageOverview, simulated: false })).toBe(false);
    expect(isStorageDetail({ ...storageRecovered, node: { ...storageRecovered.node, id: storageEscalated.node.id } })).toBe(false);
  });
  it("uses only the read credential for strictly local demo routes", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(new Response(JSON.stringify(envelope(storageOverview))))
      .mockResolvedValueOnce(new Response(JSON.stringify(envelope({ incident: storageDetected.incident }))))
      .mockResolvedValueOnce(new Response(JSON.stringify(envelope({}))));
    vi.stubGlobal("fetch", fetcher);
    const client = new APIClient("public-local-read");
    await client.storageOverview();
    await client.storageScenario({ node_key: "sim-storage-01", failure_category: "CAPACITY",
      recovery_outcome: "SUCCESS", idempotency_key: storageDetected.incident.id });
    await client.storageRemediate(storageDetected.incident.id, storageDetected.incident.id);
    expect(fetcher.mock.calls[1][0]).toBe("/api/v1/storage/demo/scenarios");
    for (const [, options] of fetcher.mock.calls) {
      expect(options.headers["X-Admin-Key"]).toBeUndefined();
      expect(options.headers["Authorization"]).toBeUndefined();
    }
  });
  it("rejects malformed data and cross-incident records without health claims", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(new Response(JSON.stringify(envelope({ ...storageOverview, nodes: undefined }))))
      .mockResolvedValueOnce(new Response(JSON.stringify(envelope(storageEscalated))));
    vi.stubGlobal("fetch", fetcher);
    const client = new APIClient();
    await expect(client.storageOverview()).rejects.toMatchObject({ status: 502 });
    await expect(client.storageIncident(storageDetected.incident.id)).rejects.toMatchObject({ status: 502 });
  });
});


describe("Storage evidence safety and complete active context", () => {
  it("keeps an older active incident and failed job visible beyond the recent history", async () => {
    reads();
    vi.mocked(APIClient.prototype.storageOverview).mockResolvedValue(envelope({
      ...storageOverview, jobs: [], total_jobs: 25, total_incidents: 25,
      incidents: [{ ...storageRecovered.incident, id: storageEscalated.incident.id }],
    }));
    render(<StorageProtection client={new APIClient()} refresh={0} incidentsOnly />);
    expect((await screen.findAllByRole("button", { name: /Storage capacity problem/ })).length).toBeGreaterThan(0);
    expect(screen.getByRole("heading", { name: "Backup problems" })).toBeInTheDocument();
  });

  it("hides stale remediation controls while changing to a different incident", async () => {
    const detail = reads();
    const other = {
      ...storageDetected, incident: {
        ...storageEscalated.incident, state: "DETECTED" as const, attempt_count: 0, version: 1,
      },
      node: storageEscalated.node, detection_job: storageEscalated.detection_job,
      runbook: storageEscalated.runbook, attempts: [], events: storageEscalated.events.slice(0, 1),
    };
    vi.mocked(APIClient.prototype.storageOverview).mockResolvedValue(envelope({
      ...storageOverview, active_incident_records: [storageDetected.incident, other.incident],
    }));
    let resolveDetail: (value: ReturnType<typeof envelope<typeof other>>) => void = () => {};
    const pending = new Promise<ReturnType<typeof envelope<typeof other>>>(resolve => { resolveDetail = resolve; });
    detail.mockImplementation(id => id === storageDetected.incident.id
      ? Promise.resolve(envelope(storageDetected)) : pending);
    render(<StorageProtection client={new APIClient()} refresh={0} incidentsOnly initialIncidentId={storageDetected.incident.id} />);
    await screen.findByRole("button", { name: "Run simulated recovery" });
    await userEvent.click(screen.getByRole("button", { name: /Backup integrity problem/ }));
    expect(screen.queryByRole("button", { name: "Run simulated recovery" })).not.toBeInTheDocument();
    resolveDetail(envelope(other));
    await screen.findByRole("button", { name: "Run simulated recovery" });
  });

  it("does not display or execute a recovery claim with inconsistent audit evidence", async () => {
    reads();
    const remediate = vi.spyOn(APIClient.prototype, "storageRemediate");
    vi.mocked(APIClient.prototype.storageIncident).mockResolvedValue(envelope({
      ...storageRecovered, recovery_verified: false, recovery_evidence_status: "INCONSISTENT",
      attempts: storageRecovered.attempts.map(attempt => ({ ...attempt, recovery_verified: false })),
    }));
    render(<StorageProtection client={new APIClient()} refresh={0} incidentsOnly initialIncidentId={storageRecovered.incident.id} />);
    await screen.findByText("Recovery evidence needs review");
    expect(screen.queryByText("Recovery verified")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run simulated recovery" })).toBeDisabled();
    expect(remediate).not.toHaveBeenCalled();
  });

  it("rejects incomplete checks, missing timeline sequences, and mismatched attempt counts", () => {
    const missing = structuredClone(storageRecovered);
    delete missing.attempts[0].evidence.checks.restore_checksum_matched;
    expect(isStorageDetail(missing)).toBe(false);
    const timeline = structuredClone(storageRecovered);
    timeline.events.splice(1, 1);
    expect(isStorageDetail(timeline)).toBe(false);
    expect(isStorageDetail({ ...storageRecovered, attempts: [] })).toBe(false);
  });
});



describe("Simulated enterprise backup context", () => {
  const profile = {
    simulated: true as const, policy_id: "sim-policy-01", dataset_id: "simulated-dataset-01",
    backup_type: "FULL" as const, schedule_interval_seconds: 86400, retention_days: 7,
    planned_bytes: 64 * 1024 ** 3, timeout_seconds: 600,
  };

  it("shows the invented policy, schedule, retention and backup size in incident evidence", async () => {
    reads();
    vi.mocked(APIClient.prototype.storageIncident).mockResolvedValue(envelope({
      ...storageDetected, detection_job: {
        ...storageDetected.detection_job,
        evidence: { ...storageDetected.detection_job.evidence, backup_profile: profile },
      },
    }));
    render(<StorageProtection client={new APIClient()} refresh={0} incidentsOnly initialIncidentId={storageDetected.incident.id} />);
    await screen.findByRole("heading", { name: "Storage capacity problem" });
    await userEvent.click(screen.getByText("Advanced: Technical evidence, incident history and audit records"));
    expect(screen.getByText(/sim-policy-01/)).toBeInTheDocument();
    expect(screen.getByText(/simulated-dataset-01/)).toBeInTheDocument();
    expect(screen.getByText(/retention_days/)).toBeInTheDocument();
    expect(screen.getByText(/planned_bytes/)).toBeInTheDocument();
  });

  it("accepts older records and rejects non-simulated or invalid new policy data", () => {
    expect(isStorageDetail(storageDetected)).toBe(true);
    const withProfile = (value: unknown) => ({
      ...storageDetected, detection_job: {
        ...storageDetected.detection_job,
        evidence: { ...storageDetected.detection_job.evidence, backup_profile: value },
      },
    });
    expect(isStorageDetail(withProfile(profile))).toBe(true);
    expect(isStorageDetail(withProfile({ ...profile, simulated: false }))).toBe(false);
    expect(isStorageDetail(withProfile({ ...profile, planned_bytes: -1 }))).toBe(false);
    expect(isStorageDetail(withProfile({ ...profile, dataset_id: "real-customer-data" }))).toBe(false);
  });
});

