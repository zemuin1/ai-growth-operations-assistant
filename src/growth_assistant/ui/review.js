const form = document.querySelector("#review-form");
const feedback = document.querySelector("#feedback");
const loading = document.querySelector("#loading");
const statusBadge = document.querySelector("#status-badge");
const actionButtons = [...document.querySelectorAll("#actions button")];
const listFields = new Set([
  "relationship_brief.known_facts",
  "relationship_brief.missing_information",
  "relationship_brief.tags",
  "follow_up_plan.follow_up_steps",
]);

let review = null;
let requestInProgress = false;

function reviewIdFromPath() {
  return window.location.pathname.split("/").filter(Boolean).at(-1);
}

function apiUrl(suffix = "") {
  return `/api/v1/processing-package-reviews/${encodeURIComponent(reviewIdFromPath())}${suffix}`;
}

function showFeedback(message, kind) {
  feedback.textContent = message;
  feedback.className = `feedback ${kind}`;
}

function clearFeedback() {
  feedback.textContent = "";
  feedback.className = "feedback";
}

function valueAtPath(object, path) {
  return path.split(".").reduce((value, key) => value[key], object);
}

function setValueAtPath(object, path, value) {
  const keys = path.split(".");
  const finalKey = keys.pop();
  const parent = keys.reduce((current, key) => current[key], object);
  parent[finalKey] = value;
}

function displayTimestamp(value) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

function setBusy(busy) {
  requestInProgress = busy;
  actionButtons.forEach((button) => { button.disabled = busy; });
}

function render(currentReview) {
  review = currentReview;
  const snapshot = review.package_snapshot;
  form.querySelectorAll("[name]").forEach((control) => {
    if (control.name === "reviewer_notes") {
      control.value = review.reviewer_notes ?? "";
      return;
    }
    const value = valueAtPath(snapshot, control.name);
    control.value = listFields.has(control.name) ? value.join("\n") : (value ?? "");
  });

  document.querySelector("#review-status").textContent = review.status;
  document.querySelector("#created-at").textContent = displayTimestamp(review.created_at);
  document.querySelector("#updated-at").textContent = displayTimestamp(review.updated_at);
  statusBadge.textContent = review.status;
  statusBadge.className = `status-badge ${review.status}`;

  const pending = review.status === "pending";
  form.querySelectorAll("[name]").forEach((control) => { control.disabled = !pending; });
  document.querySelector("#actions").hidden = !pending;
  const finalizedMessage = document.querySelector("#finalized-message");
  finalizedMessage.hidden = pending;
  finalizedMessage.textContent = pending ? "" : `This review was ${review.status} and is now read-only.`;
  form.hidden = false;
}

function packageFromForm() {
  const snapshot = structuredClone(review.package_snapshot);
  form.querySelectorAll("[name]:not([name='reviewer_notes'])").forEach((control) => {
    let value = control.value;
    if (listFields.has(control.name)) {
      value = value.split("\n").map((item) => item.trim()).filter(Boolean);
    } else if (control.name === "analysis.confidence") {
      value = Number(value);
    } else if ((control.name === "lead.email" || control.name === "lead.phone" || control.name === "lead.source") && !value) {
      value = null;
    }
    setValueAtPath(snapshot, control.name, value);
  });
  return snapshot;
}

async function parseError(response) {
  try {
    const body = await response.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) return body.detail.map((item) => item.msg).join("; ");
  } catch (_error) {
    // Fall back to a status-based message when the response has no JSON body.
  }
  return `Request failed (${response.status}).`;
}

async function request(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) throw new Error(await parseError(response));
  return response.json();
}

async function loadReview() {
  clearFeedback();
  try {
    render(await request(apiUrl()));
  } catch (error) {
    statusBadge.textContent = "Unavailable";
    showFeedback(`Unable to load review: ${error.message}`, "error");
  } finally {
    loading.hidden = true;
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (requestInProgress || !form.reportValidity()) return;
  clearFeedback();
  setBusy(true);
  try {
    const reviewerNotes = form.elements.reviewer_notes.value || null;
    review = await request(apiUrl(), {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ package_snapshot: packageFromForm(), reviewer_notes: reviewerNotes }),
    });
    render(review);
    showFeedback("Changes saved successfully.", "success");
  } catch (error) {
    showFeedback(`Unable to save changes: ${error.message}`, "error");
  } finally {
    setBusy(false);
  }
});

async function finalize(action) {
  if (requestInProgress) return;
  clearFeedback();
  setBusy(true);
  try {
    review = await request(apiUrl(`/${action}`), { method: "POST" });
    render(review);
    showFeedback(`Review ${review.status} successfully.`, "success");
  } catch (error) {
    showFeedback(`Unable to ${action} review: ${error.message}`, "error");
  } finally {
    setBusy(false);
  }
}

document.querySelector("#approve-button").addEventListener("click", () => finalize("approve"));
document.querySelector("#reject-button").addEventListener("click", () => finalize("reject"));

loadReview();
