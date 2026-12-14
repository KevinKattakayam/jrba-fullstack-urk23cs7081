// AI-assisted: OpenAI Codex.
"use strict";

const elements = {
  authSection: document.getElementById("auth-section"),
  loginForm: document.getElementById("login-form"),
  registerForm: document.getElementById("register-form"),
  userInfo: document.getElementById("user-info"),
  logoutButton: document.getElementById("logout-btn"),
  message: document.getElementById("message"),
  courtSelect: document.getElementById("court-select"),
  dateInput: document.getElementById("date-input"),
  hoursSelect: document.getElementById("hours-select"),
  slots: document.getElementById("slots"),
  quote: document.getElementById("quote"),
  bookButton: document.getElementById("book-btn"),
  myBookings: document.getElementById("my-bookings"),
};

const state = {
  courts: [],
  user: null,
  selectedHour: null,
  slotRequest: 0,
  quoteRequest: 0,
  bookingsRequest: 0,
  bookingInProgress: false,
};

function showMessage(text, kind = "info") {
  elements.message.textContent = text;
  elements.message.className = `message ${kind}`;
  elements.message.hidden = false;
}

function errorText(data, status) {
  const title = typeof data?.error === "string" ? data.error : `Request failed (${status})`;
  const details = data?.details && typeof data.details === "object"
    ? Object.entries(data.details).map(([field, value]) => `${field}: ${String(value)}`)
    : [];
  return details.length ? `${title}: ${details.join("; ")}` : title;
}

async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(path, { credentials: "same-origin", ...options });
  } catch {
    throw new Error("Unable to connect. Please try again.");
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }
  if (!response.ok) {
    const error = new Error(errorText(data, response.status));
    error.status = response.status;
    throw error;
  }
  if (!data || typeof data !== "object" || Array.isArray(data)) {
    throw new Error("Unexpected server response. Please try again.");
  }
  return data;
}

function updateBookButton() {
  elements.bookButton.disabled = !state.user || state.selectedHour === null
    || state.bookingInProgress || !elements.courtSelect.value || !elements.dateInput.value;
  elements.bookButton.textContent = state.bookingInProgress ? "Booking…" : "Book this slot";
}

function renderAuth() {
  const loggedIn = Boolean(state.user);
  elements.authSection.hidden = loggedIn;
  elements.userInfo.hidden = !loggedIn;
  elements.logoutButton.hidden = !loggedIn;
  elements.userInfo.textContent = loggedIn ? `Logged in as ${state.user.name}` : "";
  updateBookButton();
}

async function refreshQuote() {
  const requestNumber = ++state.quoteRequest;
  const courtId = elements.courtSelect.value;
  const playDate = elements.dateInput.value;
  const startHour = state.selectedHour;
  const hours = Number(elements.hoursSelect.value);
  updateBookButton();
  if (!courtId || !playDate || startHour === null) {
    elements.quote.textContent = "Choose a slot to review your booking.";
    return;
  }

  elements.quote.textContent = "Loading quote…";
  try {
    const path = buildQuoteUrl(Number(courtId), playDate, startHour, hours);
    const data = await api(path);
    if (requestNumber !== state.quoteRequest || courtId !== elements.courtSelect.value
        || playDate !== elements.dateInput.value || startHour !== state.selectedHour
        || hours !== Number(elements.hoursSelect.value)) return;
    elements.quote.textContent = quoteSummary(data);
  } catch (error) {
    if (requestNumber !== state.quoteRequest) return;
    elements.quote.textContent = `Quote unavailable: ${error.message}`;
  }
}

function selectSlot(hour) {
  state.selectedHour = hour;
  for (const button of elements.slots.querySelectorAll("button")) {
    const selected = Number(button.dataset.hour) === hour;
    button.classList.toggle("selected", selected);
    button.setAttribute("aria-pressed", String(selected));
  }
  refreshQuote();
}

async function loadSlots() {
  const requestNumber = ++state.slotRequest;
  const courtId = elements.courtSelect.value;
  const playDate = elements.dateInput.value;
  state.selectedHour = null;
  elements.slots.textContent = "Loading availability…";
  refreshQuote();
  if (!courtId || !playDate) {
    elements.slots.textContent = "Choose a court and date to see availability.";
    return;
  }

  try {
    const path = `/api/courts/${encodeURIComponent(courtId)}/slots?date=${encodeURIComponent(playDate)}`;
    const data = await api(path);
    if (requestNumber !== state.slotRequest || courtId !== elements.courtSelect.value
        || playDate !== elements.dateInput.value) return;
    if (!Array.isArray(data.slots) || data.slots.length !== 16) {
      throw new Error("Availability could not be displayed. Please try again.");
    }
    const buttons = data.slots.map((slot) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = `slot ${slot.available ? "available" : "booked"}`;
      button.dataset.hour = String(slot.hour);
      button.textContent = slotLabel(slot.hour);
      button.disabled = !slot.available;
      button.setAttribute("aria-pressed", "false");
      if (slot.available) button.addEventListener("click", () => selectSlot(slot.hour));
      return button;
    });
    elements.slots.replaceChildren(...buttons);
  } catch (error) {
    if (requestNumber !== state.slotRequest) return;
    elements.slots.textContent = "Availability could not be loaded.";
    showMessage(error.message, "error");
  }
}

async function loadCourts() {
  try {
    const data = await api("/api/courts");
    if (!Array.isArray(data.courts)) throw new Error("Court list could not be displayed.");
    state.courts = data.courts;
    const options = data.courts.map((court) => {
      const option = document.createElement("option");
      option.value = String(court.id);
      option.textContent = `${court.name} · ${court.sport}`;
      return option;
    });
    elements.courtSelect.replaceChildren(...options);
    if (options.length) elements.courtSelect.value = options[0].value;
    await loadSlots();
  } catch (error) {
    elements.courtSelect.replaceChildren();
    elements.slots.textContent = "Courts could not be loaded.";
    showMessage(error.message, "error");
  }
}

function emptyBookings(text) {
  const item = document.createElement("li");
  item.className = "empty-state";
  item.textContent = text;
  elements.myBookings.replaceChildren(item);
}

function renderBookings(bookings) {
  if (!bookings.length) {
    emptyBookings("No bookings yet. Pick a court and make your first reservation.");
    return;
  }
  const items = bookings.map((booking) => {
    const item = document.createElement("li");
    item.className = "booking-item";
    item.dataset.id = String(booking.id);

    const main = document.createElement("div");
    main.className = "booking-main";
    const name = document.createElement("strong");
    name.textContent = booking.court_name;
    const meta = document.createElement("span");
    meta.className = "booking-meta";
    const duration = `${booking.hours} ${booking.hours === 1 ? "hour" : "hours"}`;
    meta.textContent = `${booking.play_date} · ${slotLabel(booking.start_hour)} · ${duration} · ${formatRupees(booking.amount)}`;
    main.append(name, meta);

    const actions = document.createElement("div");
    actions.className = "booking-actions";
    const status = document.createElement("span");
    status.className = booking.status === "cancelled" ? "status cancelled" : "status";
    status.textContent = booking.status;
    actions.append(status);
    if (booking.status === "booked") {
      const cancel = document.createElement("button");
      cancel.type = "button";
      cancel.className = "cancel-btn";
      cancel.textContent = "Cancel booking";
      cancel.addEventListener("click", () => cancelBooking(booking.id, cancel));
      actions.append(cancel);
    }
    item.append(main, actions);
    return item;
  });
  elements.myBookings.replaceChildren(...items);
}

async function loadBookings() {
  const requestNumber = ++state.bookingsRequest;
  if (!state.user) {
    emptyBookings("Log in to view your bookings.");
    return;
  }
  const userId = state.user.id;
  try {
    const data = await api("/api/bookings/mine");
    if (requestNumber !== state.bookingsRequest || state.user?.id !== userId) return;
    if (!Array.isArray(data.bookings)) throw new Error("Bookings could not be displayed.");
    renderBookings(data.bookings);
  } catch (error) {
    if (requestNumber !== state.bookingsRequest) return;
    emptyBookings("Bookings could not be loaded.");
    showMessage(error.message, "error");
  }
}

async function authenticate(path, payload, form) {
  const button = form.querySelector('button[type="submit"]');
  button.disabled = true;
  try {
    const data = await api(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!data.user || typeof data.user.name !== "string") {
      throw new Error("Unexpected server response. Please try again.");
    }
    state.user = data.user;
    form.reset();
    renderAuth();
    showMessage(`Welcome, ${data.user.name}.`, "success");
    await loadBookings();
  } catch (error) {
    showMessage(error.message, "error");
  } finally {
    button.disabled = false;
  }
}

async function cancelBooking(id, button) {
  button.disabled = true;
  try {
    await api(`/api/bookings/${encodeURIComponent(id)}/cancel`, { method: "POST" });
    showMessage(`Booking #${id} cancelled.`, "success");
    await Promise.all([loadSlots(), loadBookings()]);
  } catch (error) {
    button.disabled = false;
    showMessage(error.message, "error");
  }
}

elements.loginForm.addEventListener("submit", (event) => {
  event.preventDefault();
  authenticate("/api/auth/login", {
    email: elements.loginForm.elements.email.value,
    password: elements.loginForm.elements.password.value,
  }, elements.loginForm);
});

elements.registerForm.addEventListener("submit", (event) => {
  event.preventDefault();
  authenticate("/api/auth/register", {
    name: elements.registerForm.elements.name.value,
    email: elements.registerForm.elements.email.value,
    password: elements.registerForm.elements.password.value,
  }, elements.registerForm);
});

elements.logoutButton.addEventListener("click", async () => {
  elements.logoutButton.disabled = true;
  try {
    await api("/api/auth/logout", { method: "POST" });
    state.user = null;
    ++state.bookingsRequest;
    renderAuth();
    emptyBookings("Log in to view your bookings.");
    showMessage("You have logged out.", "success");
  } catch (error) {
    showMessage(error.message, "error");
  } finally {
    elements.logoutButton.disabled = false;
  }
});

elements.courtSelect.addEventListener("change", loadSlots);
elements.dateInput.addEventListener("change", loadSlots);
elements.hoursSelect.addEventListener("change", refreshQuote);

elements.bookButton.addEventListener("click", async () => {
  if (state.bookingInProgress || !state.user || state.selectedHour === null) return;
  state.bookingInProgress = true;
  updateBookButton();
  try {
    const data = await api("/api/bookings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        court_id: Number(elements.courtSelect.value),
        date: elements.dateInput.value,
        start_hour: state.selectedHour,
        hours: Number(elements.hoursSelect.value),
      }),
    });
    if (!Number.isInteger(data.id) || !Number.isInteger(data.amount)) {
      throw new Error("Unexpected server response. Please try again.");
    }
    showMessage(`Booked #${data.id} for ${formatRupees(data.amount)}.`, "success");
    await Promise.all([loadSlots(), loadBookings()]);
  } catch (error) {
    showMessage(error.message, "error");
  } finally {
    state.bookingInProgress = false;
    updateBookButton();
  }
});

async function initialize() {
  elements.dateInput.value = todayISO();
  renderAuth();
  refreshQuote();
  emptyBookings("Log in to view your bookings.");
  await Promise.all([
    loadCourts(),
    (async () => {
      try {
        const data = await api("/api/auth/me");
        if (!data.user) throw new Error("Unexpected server response. Please try again.");
        state.user = data.user;
        renderAuth();
        await loadBookings();
      } catch (error) {
        if (error.status !== 401) showMessage(error.message, "error");
      }
    })(),
  ]);
}

initialize();
