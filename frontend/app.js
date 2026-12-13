const form = document.querySelector("#chat-form");
const input = document.querySelector("#message-input");
const sendButton = document.querySelector("#send-button");
const messagesElement = document.querySelector("#messages");
const conversationElement = document.querySelector("#conversation");
const scrollLatestButton = document.querySelector("#scroll-latest");
const welcome = document.querySelector("#welcome");
const providerSelect = document.querySelector("#provider-select");
const statusText = document.querySelector("#connection-status");
const statusDot = document.querySelector(".status-dot");

const conversation = [];

function scrollToLatest() {
  conversationElement.scrollTo({ top: conversationElement.scrollHeight, behavior: "smooth" });
}

conversationElement.addEventListener("scroll", () => {
  const remaining = conversationElement.scrollHeight - conversationElement.scrollTop - conversationElement.clientHeight;
  scrollLatestButton.hidden = remaining < 80;
});

scrollLatestButton.addEventListener("click", scrollToLatest);

function addMessage(role, content, metadata = "") {
  const row = document.createElement("article");
  row.className = `message ${role}`;

  const body = document.createElement("div");
  body.className = "message-body";
  if (role === "assistant") {
    const label = document.createElement("div");
    label.className = "message-label";
    label.textContent = "NexusAI";
    body.append(label);
  }
  const text = document.createElement("div");
  text.className = "message-text";
  text.textContent = content;
  body.append(text);

  if (metadata) {
    const meta = document.createElement("div");
    meta.className = "message-meta";
    meta.textContent = metadata;
    body.append(meta);
  }

  row.append(body);
  messagesElement.append(row);
  scrollToLatest();
  return row;
}

async function loadProviders() {
  try {
    const response = await fetch("/providers");
    if (!response.ok) throw new Error("The local API is unavailable.");
    const data = await response.json();
    providerSelect.replaceChildren();
    for (const name of data.available) {
      const option = document.createElement("option");
      option.value = name;
      option.textContent = name === "openai" ? "OpenAI" : "Gemini";
      option.selected = name === data.primary;
      providerSelect.append(option);
    }
    statusText.textContent = "Online";
    statusDot.classList.add("online");
  } catch {
    statusText.textContent = "Offline";
    statusDot.classList.add("offline");
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const content = input.value.trim();
  if (!content || sendButton.disabled) return;

  welcome.hidden = true;
  conversation.push({ role: "user", content });
  addMessage("user", content);
  input.value = "";
  input.style.height = "auto";
  sendButton.disabled = true;
  const pending = addMessage("assistant", "Thinking…");
  pending.querySelector(".message-text").classList.add("typing");

  try {
    const response = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({
        messages: conversation,
        provider: providerSelect.value,
        temperature: 0.2
      })
    });
    const result = await response.json();
    if (!response.ok) {
      const detail = Array.isArray(result.detail)
        ? result.detail.map((item) => item.msg).join("; ")
        : result.detail || "The request failed.";
      throw new Error(detail);
    }

    conversation.push({ role: "assistant", content: result.content });
    const usage = result.usage || {};
    const metadata = `${result.provider} · ${result.model} · ${usage.total_tokens ?? 0} tokens · ${result.latency_ms} ms`;
    pending.querySelector(".message-text").classList.remove("typing");
    pending.querySelector(".message-text").textContent = result.content;
    const meta = document.createElement("div");
    meta.className = "message-meta";
    meta.textContent = metadata;
    pending.querySelector(".message-body").append(meta);
    scrollToLatest();
  } catch (error) {
    pending.querySelector(".message-text").classList.remove("typing");
    pending.classList.add("is-error");
    pending.querySelector(".message-text").textContent = /429|rate.?limit|quota|insufficient_quota/i.test(error.message)
      ? "OpenAI is temporarily rate-limited or out of quota. Check your API usage and billing, then try again."
      : "I couldn’t get a response just now. Check your connection and try again.";
    scrollToLatest();
  } finally {
    sendButton.disabled = false;
    input.focus();
  }
});

input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});

input.addEventListener("input", () => {
  input.style.height = "auto";
  input.style.height = `${Math.min(input.scrollHeight, 170)}px`;
});

document.querySelector("#new-chat").addEventListener("click", () => {
  conversation.length = 0;
  messagesElement.replaceChildren();
  welcome.hidden = false;
  conversationElement.scrollTop = 0;
  scrollLatestButton.hidden = true;
  input.focus();
});

document.querySelectorAll(".suggestion").forEach((button) => {
  button.addEventListener("click", () => {
    input.value = button.firstChild.textContent.trim();
    form.requestSubmit();
  });
});

loadProviders();
