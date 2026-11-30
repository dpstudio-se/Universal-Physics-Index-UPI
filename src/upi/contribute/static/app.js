const form = document.getElementById("contribute-form");
const list = document.getElementById("node-list");
const preview = document.getElementById("address-preview");
const statusEl = document.getElementById("form-status");
const robustnessLens = document.getElementById("robustness-lens");
const nodesStatus = document.getElementById("nodes-status");
const submitButton = form.querySelector('button[type="submit"]');
const searchBox = document.getElementById("search-box");
let activeNodeRequest;
let searchTimer;

function addressFromForm(data) {
  return `UPI<${data.get("domain")},${data.get("generation")},${data.get("torus")},${data.get("node")}>`;
}

function refreshPreview() {
  const data = new FormData(form);
  preview.textContent = addressFromForm(data);
}

function updateRequirements() {
  const status = form.elements.status.value;
  form.elements.evidence_source.required = status === "HYP" || status === "DER";
  form.elements.falsification.required = status === "HYP";
  form.elements.stop_reason.required = status === "STOP";
}

["domain", "generation", "torus", "node"].forEach((name) => {
  form.elements[name].addEventListener("input", refreshPreview);
});
form.elements.status.addEventListener("change", updateRequirements);
form.addEventListener("reset", () => setTimeout(updateRequirements, 0));
updateRequirements();
refreshPreview();

function renderNode(node, prepend = false) {
  const item = document.createElement("li");
  const payload = node.payload || {};
  const view = node.status_view || { display_status: node.status };
  const statusLabel = view.promoted
    ? `${view.display_status} (${view.scope}) · canonical ${view.canonical_status}`
    : view.display_status;
  const title = document.createElement("strong");
  title.textContent = payload.title || node.title;
  const status = document.createElement("div");
  status.className = "status";
  status.textContent = `${statusLabel} · ${node.address}`;
  const description = document.createElement("p");
  description.textContent = payload.description || "";
  item.append(title, status, description);
  if (prepend) list.prepend(item);
  else list.append(item);
}

async function loadNodes() {
  if (activeNodeRequest) activeNodeRequest.abort();
  const request = new AbortController();
  activeNodeRequest = request;
  nodesStatus.textContent = "Loading live index…";
  nodesStatus.className = "hint";

  const params = new URLSearchParams();
  if (searchBox && searchBox.value) params.set("q", searchBox.value);
  if (robustnessLens && robustnessLens.checked) {
    params.set("evidence_lens", "linked-robustness");
  }
  const query = params.toString();
  try {
    const response = await fetch(`/api/nodes${query ? `?${query}` : ""}`, {
      signal: request.signal,
    });
    const body = await response.json();
    if (!response.ok) {
      throw new Error((body.errors || [`HTTP ${response.status}`]).join(" · "));
    }
    if (!Array.isArray(body.nodes)) throw new Error("Node response must contain a nodes array.");
    if (request.signal.aborted) return;

    list.replaceChildren();
    body.nodes.forEach((node) => renderNode(node));
    nodesStatus.textContent = body.nodes.length
      ? `${body.nodes.length} record${body.nodes.length === 1 ? "" : "s"} shown.`
      : "No records match this search.";
  } catch (error) {
    if (error.name === "AbortError") return;
    console.error("Could not load the live index.", error);
    nodesStatus.textContent = "Could not load the live index. Check your connection and try again.";
    nodesStatus.className = "bad";
  } finally {
    if (activeNodeRequest === request) activeNodeRequest = null;
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  statusEl.textContent = "Validating…";
  statusEl.className = "";
  const data = new FormData(form);
  submitButton.disabled = true;
  const payload = {
    address: addressFromForm(data),
    title: data.get("title"),
    description: data.get("description"),
    status: data.get("status"),
    information_layer: "PUBLIC",
    verification_type: "software_test",
    claims_experimental_verification: false,
    confusion_guard: data.get("confusion_guard") || undefined,
  };
  if (data.get("equation")) payload.equations = [data.get("equation")];
  if (data.get("evidence_source")) {
    payload.evidence = [{ type: "other", source: data.get("evidence_source") }];
    payload.primary_sources = [data.get("evidence_source")];
  }
  if (data.get("falsification")) payload.falsification_conditions = [data.get("falsification")];
  if (data.get("stop_reason")) payload.stop_reason = data.get("stop_reason");

  try {
    const response = await fetch("/api/nodes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const body = await response.json();
    if (!response.ok) {
      statusEl.textContent = (body.errors || ["rejected"]).join(" · ");
      statusEl.className = "bad";
      return;
    }
    statusEl.textContent = `Added ${body.address}`;
    statusEl.className = "ok";
    form.reset();
    form.elements.status.value = "SYM";
    updateRequirements();
    refreshPreview();
    loadNodes();
  } catch (error) {
    console.error("Could not submit the contribution.", error);
    statusEl.textContent = "Could not submit the record. Check your connection and try again.";
    statusEl.className = "bad";
  } finally {
    submitButton.disabled = false;
  }
});

function listen() {
  const stream = new EventSource("/api/events");
  stream.onmessage = (message) => {
    try {
      const event = JSON.parse(message.data);
      if (event.kind === "contribution") loadNodes();
    } catch (error) {
      console.error("Could not read a live index event.", error);
    }
  };
}

loadNodes();
listen();
if (searchBox) {
  searchBox.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(loadNodes, 200);
  });
}
if (robustnessLens) robustnessLens.addEventListener("change", () => loadNodes());

const ingestStatus = document.getElementById("ingest-status");
const batchFile = document.getElementById("batch-file");

async function ingest(mode) {
  const file = batchFile.files[0];
  if (!file) {
    ingestStatus.textContent = "Choose a JSON batch file first.";
    ingestStatus.className = "bad";
    return;
  }
  ingestStatus.textContent = mode === "check" ? "Checking…" : "Inserting…";
  ingestStatus.className = "";
  let payload;
  try {
    payload = JSON.parse(await file.text());
  } catch {
    ingestStatus.textContent = "File is not valid JSON.";
    ingestStatus.className = "bad";
    return;
  }
  try {
    const response = await fetch(`/api/ingest?mode=${mode}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const body = await response.json();
    ingestStatus.textContent = JSON.stringify(body, null, 2);
    ingestStatus.className = response.ok && body.ok ? "ok" : "bad";
    if (mode === "insert") loadNodes();
  } catch (error) {
    console.error("Could not process the uploaded batch.", error);
    ingestStatus.textContent = "Could not reach the server. The batch was not confirmed.";
    ingestStatus.className = "bad";
  }
}

document.getElementById("check-batch").addEventListener("click", () => ingest("check"));
document.getElementById("insert-batch").addEventListener("click", () => ingest("insert"));
