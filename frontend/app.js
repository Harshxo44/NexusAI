const HISTORY_KEY = "nexusai.history.v1";
const form = document.querySelector("#chat-form");
const input = document.querySelector("#message-input");
const sendButton = document.querySelector("#send-button");
const messagesElement = document.querySelector("#messages");
const conversationElement = document.querySelector("#conversation");
const scrollLatestButton = document.querySelector("#scroll-latest");
const welcome = document.querySelector("#welcome");
const providerSelect = document.querySelector("#provider-select");
const chatTitleElement = document.querySelector("#chat-title");
const statusText = document.querySelector("#connection-status");
const statusDot = document.querySelector(".status-dot");
const chatHistoryElement = document.querySelector("#chat-history");
const documentListElement = document.querySelector("#document-list");
const uploadStatus = document.querySelector("#upload-status");
const pdfInput = document.querySelector("#pdf-file");
const attachPdfButton = document.querySelector("#attach-pdf");
const composer = document.querySelector(".composer");

let storageProblem = false;
let documents = [];
let primaryProvider = "openai";
let providersLoaded = false;
let state = loadHistory();

function loadHistory() {
  try {
    const saved = localStorage.getItem(HISTORY_KEY);
    if (!saved) return { activeChatId: null, chats: [] };
    const parsed = JSON.parse(saved);
    if (!parsed || !Array.isArray(parsed.chats)) throw new Error("Invalid saved history");
    const chats = parsed.chats.filter((chat) =>
      typeof chat?.id === "string"
      && Array.isArray(chat.messages)
      && chat.messages.every((message) =>
        ["user", "assistant"].includes(message.role) && typeof message.content === "string")
    );
    return {
      activeChatId: typeof parsed.activeChatId === "string" ? parsed.activeChatId : null,
      chats
    };
  } catch {
    storageProblem = true;
    return { activeChatId: null, chats: [] };
  }
}

function persistHistory() {
  state.chats = state.chats.slice(0, 25);
  try {
    localStorage.setItem(HISTORY_KEY, JSON.stringify(state));
    storageProblem = false;
  } catch {
    storageProblem = true;
    statusText.textContent = "History not saved";
    statusDot.classList.remove("online");
    statusDot.classList.add("offline");
  }
}

function activeChat() {
  return state.chats.find((chat) => chat.id === state.activeChatId);
}

function setStatus(online) {
  statusText.textContent = storageProblem ? "History not saved" : online ? "Online" : "Offline";
  statusDot.classList.toggle("online", online && !storageProblem);
  statusDot.classList.toggle("offline", !online || storageProblem);
}

function setUploadStatus(message, state = "") {
  uploadStatus.textContent = message;
  uploadStatus.dataset.state = state;
  uploadStatus.setAttribute("aria-busy", String(state === "loading"));
}

function scrollToLatest() {
  conversationElement.scrollTo({ top: conversationElement.scrollHeight, behavior: "smooth" });
}

conversationElement.addEventListener("scroll", () => {
  const remaining = conversationElement.scrollHeight - conversationElement.scrollTop - conversationElement.clientHeight;
  scrollLatestButton.hidden = remaining < 80;
});

scrollLatestButton.addEventListener("click", scrollToLatest);

function addMessage(role, content, metadata = "", sources = [], isError = false, shouldScroll = true) {
  const row = document.createElement("article");
  row.className = `message ${role}${isError ? " is-error" : ""}`;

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
  if (sources.length) {
    const sourceList = document.createElement("div");
    sourceList.className = "message-sources";
    sourceList.textContent = `Sources: ${sources.join(" · ")}`;
    body.append(sourceList);
  }

  row.append(body);
  messagesElement.append(row);
  if (shouldScroll) scrollToLatest();
  return row;
}

function renderMessages() {
  messagesElement.replaceChildren();
  const chat = activeChat();
  const history = chat?.messages ?? [];
  for (const message of history) {
    addMessage(
      message.role,
      message.content,
      message.metadata ?? "",
      message.sources ?? [],
      false,
      false
    );
  }
  welcome.hidden = history.length > 0;
  conversationElement.scrollTop = conversationElement.scrollHeight;
  scrollLatestButton.hidden = true;
}

function renderChatHistory() {
  chatTitleElement.textContent = activeChat()?.title || "New chat";
  chatHistoryElement.replaceChildren();
  for (const chat of state.chats) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `history-item${chat.id === state.activeChatId ? " active" : ""}`;
    button.textContent = chat.title || "New chat";
    button.title = button.textContent;
    button.addEventListener("click", () => switchChat(chat.id));
    chatHistoryElement.append(button);
  }
  syncProviderSelection();
}

function syncProviderSelection() {
  const savedProvider = activeChat()?.provider;
  if (!providersLoaded) return;
  const available = [...providerSelect.options].map((option) => option.value);
  const selectedProvider = available.includes(savedProvider) ? savedProvider : primaryProvider;
  providerSelect.value = selectedProvider;
  const chat = activeChat();
  if (chat && chat.provider !== selectedProvider) {
    chat.provider = selectedProvider;
    persistHistory();
  }
}

function renderDocuments() {
  documentListElement.replaceChildren();
  documentListElement.hidden = documents.length === 0;
  for (const documentInfo of documents) {
    const chip = document.createElement("div");
    chip.className = "document-chip";
    const name = document.createElement("span");
    name.className = "document-name";
    name.textContent = `${documentInfo.filename} · ${documentInfo.page_count}p`;
    name.title = documentInfo.filename;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "remove-document";
    remove.textContent = "×";
    remove.setAttribute("aria-label", `Remove ${documentInfo.filename}`);
    remove.addEventListener("click", () => removeDocument(documentInfo.id));
    chip.append(name, remove);
    documentListElement.append(chip);
  }
}

async function loadDocuments(chatId) {
  try {
    const response = await fetch(`/documents?session_id=${encodeURIComponent(chatId)}`);
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Could not load PDFs.");
    if (state.activeChatId === chatId) {
      documents = result.documents;
      renderDocuments();
    }
    return result.documents;
  } catch (error) {
    if (state.activeChatId === chatId) {
      setUploadStatus(`Could not load attached PDFs: ${error.message}`, "error");
    }
    return null;
  }
}

async function removeDocument(documentId) {
  const chatId = state.activeChatId;
  try {
    const response = await fetch(
      `/documents/${encodeURIComponent(documentId)}?session_id=${encodeURIComponent(chatId)}`,
      { method: "DELETE" }
    );
    if (!response.ok) {
      const result = await response.json();
      throw new Error(result.detail || "Could not remove this PDF.");
    }
    setUploadStatus("");
    await loadDocuments(chatId);
  } catch (error) {
    setUploadStatus(error.message, "error");
  }
}

function switchChat(chatId) {
  const chat = state.chats.find((item) => item.id === chatId);
  if (!chat) return;
  state.activeChatId = chatId;
  persistHistory();
  documents = [];
  setUploadStatus("");
  renderChatHistory();
  renderMessages();
  renderDocuments();
  loadDocuments(chatId);
}

function createChat() {
  const chat = {
    id: crypto.randomUUID(),
    title: "New chat",
    provider: providerSelect.value || primaryProvider,
    messages: [],
    updatedAt: new Date().toISOString()
  };
  state.chats.unshift(chat);
  state.activeChatId = chat.id;
  state.chats = state.chats.slice(0, 25);
  documents = [];
  setUploadStatus("");
  persistHistory();
  renderChatHistory();
  renderMessages();
  renderDocuments();
  loadDocuments(chat.id);
}

async function loadProviders() {
  try {
    const response = await fetch("/providers");
    if (!response.ok) throw new Error("The local API is unavailable.");
    const data = await response.json();
    primaryProvider = data.primary;
    providerSelect.replaceChildren();
    for (const name of data.available) {
      const option = document.createElement("option");
      option.value = name;
      option.textContent = {
        openai: "OpenAI",
        gemini: "Gemini",
        local: "Local knowledge"
      }[name] || name;
      providerSelect.append(option);
    }
    providersLoaded = true;
    syncProviderSelection();
    setStatus(true);
  } catch {
    setStatus(false);
  }
}

providerSelect.addEventListener("change", () => {
  const chat = activeChat();
  if (!chat) return;
  chat.provider = providerSelect.value;
  persistHistory();
});

async function uploadPdf(file) {
  if (!file) return;
  if (!file.name.toLowerCase().endsWith(".pdf") || file.size > 10 * 1024 * 1024) {
    setUploadStatus("Choose a PDF no larger than 10 MB.", "error");
    return;
  }

  const chatId = state.activeChatId;
  if (!chatId) {
    setUploadStatus("Start a chat before attaching a PDF.", "error");
    return;
  }

  const formData = new FormData();
  formData.append("session_id", chatId);
  formData.append("file", file);
  setUploadStatus(`Uploading ${file.name}…`, "loading");
  attachPdfButton.disabled = true;
  try {
    const response = await fetch("/documents", { method: "POST", body: formData });
    let result;
    try {
      result = await response.json();
    } catch {
      throw new Error(`The server returned an unreadable response (${response.status}).`);
    }
    if (!response.ok) {
      throw new Error(result.detail || `PDF upload failed (${response.status}).`);
    }

    const loadedDocuments = await loadDocuments(chatId);
    if (state.activeChatId !== chatId) return;
    if (!loadedDocuments?.some((documentInfo) => documentInfo.id === result.id)) {
      if (loadedDocuments) {
        setUploadStatus("The PDF uploaded, but it did not appear in this chat. Try again.", "error");
      }
      return;
    }
    setUploadStatus(
      `${result.filename} is ready (${result.page_count} pages). Ask a question about it below.`,
      "success"
    );
  } catch (error) {
    const message = error instanceof TypeError && /fetch/i.test(error.message)
      ? "Could not reach the local API. Check that NexusAI is running, then try again."
      : error.message;
    if (state.activeChatId === chatId) setUploadStatus(message, "error");
  } finally {
    attachPdfButton.disabled = false;
  }
}

attachPdfButton.addEventListener("click", () => pdfInput.click());
pdfInput.addEventListener("change", () => {
  const file = pdfInput.files?.[0];
  pdfInput.value = "";
  uploadPdf(file);
});

composer.addEventListener("dragover", (event) => {
  if ([...event.dataTransfer.types].includes("Files")) {
    event.preventDefault();
    composer.classList.add("is-drop-target");
  }
});
composer.addEventListener("dragleave", (event) => {
  if (!composer.contains(event.relatedTarget)) composer.classList.remove("is-drop-target");
});
composer.addEventListener("drop", (event) => {
  event.preventDefault();
  composer.classList.remove("is-drop-target");
  const files = [...(event.dataTransfer.files || [])];
  if (files.length > 1) {
    setUploadStatus("Attach one PDF at a time.", "error");
    return;
  }
  if (files[0]) uploadPdf(files[0]);
});

for (const suggestion of document.querySelectorAll(".suggestion")) {
  suggestion.addEventListener("click", () => {
    input.value = suggestion.dataset.prompt || "";
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.focus();
  });
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const content = input.value.trim();
  if (!content || sendButton.disabled) return;

  const chat = activeChat();
  if (!chat) return;
  welcome.hidden = true;
  chat.messages.push({ role: "user", content });
  if (chat.title === "New chat") chat.title = content.slice(0, 42);
  chat.updatedAt = new Date().toISOString();
  persistHistory();
  renderChatHistory();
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
        messages: chat.messages.map(({ role, content: messageContent }) => ({
          role,
          content: messageContent
        })),
        provider: providerSelect.value,
        temperature: 0.2,
        session_id: chat.id,
        document_ids: documents.map((documentInfo) => documentInfo.id)
      })
    });
    const result = await response.json();
    if (!response.ok) {
      const detail = Array.isArray(result.detail)
        ? result.detail.map((item) => item.msg).join("; ")
        : result.detail || "The request failed.";
      if (providerSelect.value === "local" && response.status === 404) {
        throw new Error("No matching local source. Try another topic, attach a PDF, or choose OpenAI.");
      }
      throw new Error(detail);
    }

    const usage = result.usage || {};
    const metadata = `${result.provider} · ${result.model} · ${usage.total_tokens ?? 0} tokens · ${result.latency_ms} ms`;
    const assistantMessage = {
      role: "assistant",
      content: result.content,
      metadata,
      sources: result.sources || []
    };
    chat.messages.push(assistantMessage);
    chat.updatedAt = new Date().toISOString();
    persistHistory();
    if (pending.isConnected) {
      pending.remove();
      addMessage(
        assistantMessage.role,
        assistantMessage.content,
        assistantMessage.metadata,
        assistantMessage.sources
      );
    }
    renderChatHistory();
  } catch (error) {
    if (pending.isConnected) {
      pending.querySelector(".message-text").classList.remove("typing");
      pending.classList.add("is-error");
      pending.querySelector(".message-text").textContent = /429|rate.?limit|quota|insufficient_quota/i.test(error.message)
        ? "OpenAI is temporarily rate-limited or out of quota. Check your API usage and billing, then try again."
        : error.message.startsWith("No matching local source")
          ? error.message
          : "I couldn’t get a response just now. Check your connection and try again.";
      scrollToLatest();
    }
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
  if (activeChat()?.messages.length === 0 && documents.length === 0) return;
  createChat();
  input.focus();
});

if (!activeChat()) {
  createChat();
} else {
  documents = [];
  renderChatHistory();
  renderMessages();
  loadDocuments(state.activeChatId);
}
loadProviders();
