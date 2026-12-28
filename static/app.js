const form = document.querySelector("#chat-form");
const input = document.querySelector("#message-input");
const messages = document.querySelector("#messages");
const statusLine = document.querySelector("#status");
const sendButton = document.querySelector("#send-button");
const dialog = document.querySelector("#settings-dialog");
const tokenInput = document.querySelector("#access-token");

let accessToken = "";

function addMessage(role, text) {
  const item = document.createElement("div");
  item.className = "message " + role;
  item.textContent = text;
  messages.appendChild(item);
  item.scrollIntoView({ behavior: "smooth", block: "end" });
}

document.querySelector("#settings-button").addEventListener("click", () => {
  tokenInput.value = accessToken;
  dialog.showModal();
});

document.querySelector("#clear-token").addEventListener("click", () => {
  accessToken = "";
  tokenInput.value = "";
  statusLine.textContent = "توکن این نشست پاک شد.";
});

dialog.addEventListener("close", () => {
  accessToken = tokenInput.value.trim();
  statusLine.textContent = "تنظیم دسترسی برای همین نشست به‌روزرسانی شد.";
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = input.value.trim();
  if (!message) return;

  addMessage("user", message);
  input.value = "";
  sendButton.disabled = true;
  statusLine.textContent = "در حال دریافت پاسخ...";

  try {
    const headers = { "Content-Type": "application/json" };
    if (accessToken) headers.Authorization = "Bearer " + accessToken;

    const response = await fetch("/api/chat", {
      method: "POST",
      headers,
      body: JSON.stringify({ message })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "خطای نامشخص");
    addMessage("assistant", data.reply);
    statusLine.textContent = "پاسخ از مدل " + data.model;
  } catch (error) {
    addMessage("assistant", "پاسخ دریافت نشد: " + error.message);
    statusLine.textContent = "اتصال یا تنظیمات موتور مدل را بررسی کن.";
  } finally {
    sendButton.disabled = false;
    input.focus();
  }
});
