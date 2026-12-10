let token = "";
let currentUser = {};
let currentRole = "";

const $ = id => document.getElementById(id);

async function api(path, options = {}) {
    options.headers = {
        ...(options.headers || {}),
        Authorization: `Bearer ${token}`
    };

    const response = await fetch(path, options);
    const data = await response.json().catch(() => ({}));

   if (!response.ok) {
    const message = typeof data.detail === "string"
        ? data.detail
        : JSON.stringify(data.detail || "Login failed");
    throw new Error(message);
}
    return data;
}

function showMessage(id, message, success = false) {
    const element = $(id);
    element.textContent = message;
    element.style.color = success ? "#078d80" : "#d33";
}

$("loginForm").addEventListener("submit", async event => {
    event.preventDefault();

    try {
        const response = await fetch("/auth/login", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                email: $("email").value,
                password: $("password").value
            })
        });

        const data = await response.json();

        if (!response.ok) throw new Error(data.detail || "Login failed");

        token = data.access_token;
        const payload = JSON.parse(atob(token.split(".")[1]));
        currentRole = payload.role;
        currentUser = {
            name: payload.name || payload.email || "Campus User",
            role: currentRole
        };

        $("loginPage").classList.add("hidden");
        $("appPage").classList.remove("hidden");
        $("userName").textContent = currentUser.name;
        $("userRole").textContent = currentRole.replace("_", " ").toUpperCase();

        buildNavigation();
        showPage("dashboard");
    } catch (error) {
        showMessage("loginMessage", error.message);
    }
});

const menus = {
    student: [
        ["dashboard", "⌂ Dashboard"],
        ["submit", "+ Register Complaint"],
        ["complaints", "▤ My Complaints"],
        ["chat", "✦ AI Chatbot"]
    ],
    teacher: [
        ["dashboard", "⌂ Dashboard"],
        ["submit", "+ Register Complaint"],
        ["complaints", "▤ My Complaints"],
        ["chat", "✦ AI Chatbot"]
    ],
    admin: [
        ["dashboard", "⌂ Dashboard"],
        ["complaints", "▤ All Complaints"],
        ["assign", "＋ Assign Task"],
        ["verify", "✓ Verify Tasks"],
        ["insights", "✦ Campus Insights"]
    ],
    maintenance: [
        ["dashboard", "⌂ Dashboard"],
        ["tasks", "▤ My Tasks"]
    ],
    hod: [
        ["dashboard", "⌂ Dashboard"],
        ["complaints", "▤ Complaints"]
    ],
    vice_principal: [
        ["dashboard", "⌂ Dashboard"],
        ["complaints", "▤ Complaints"]
    ],
    principal: [
        ["dashboard", "⌂ Dashboard"],
        ["complaints", "▤ Complaints"]
    ]
};

function buildNavigation() {
    const items = menus[currentRole] || menus.student;
    $("navigation").innerHTML = items.map(([id, label]) =>
        `<button onclick="showPage('${id}')" id="nav-${id}">${label}</button>`
    ).join("");
}

const sectionIds = [
    "dashboard", "submit", "complaints", "chat",
    "assign", "tasks", "verify", "insights"
];

async function showPage(page) {
    sectionIds.forEach(id => {
        $(id + "Section").classList.add("hidden");
        const nav = $("nav-" + id);
        if (nav) nav.classList.remove("active");
    });

    $(page + "Section").classList.remove("hidden");
    const nav = $("nav-" + page);
    if (nav) nav.classList.add("active");

    $("pageTitle").textContent =
        page.charAt(0).toUpperCase() + page.slice(1);

    try {
        if (page === "dashboard") await loadDashboard();
        if (page === "complaints") await loadComplaints();
        if (page === "tasks") await loadTasks();
        if (page === "insights") await loadInsights();
    } catch (error) {
        showMessage("globalMessage", error.message);
    }
}

async function loadDashboard() {
    let records;
    let list = [];

    if (currentRole === "student" || currentRole === "teacher") {
        records = await api("/complaints/my-complaints");
        list = Array.isArray(records)
            ? records
            : (records.complaints || records.tasks || []);

        $("stats").innerHTML = statCard("My Complaints", list.length);
        $("recentComplaints").innerHTML = makeTable(list);

    } else if (currentRole === "maintenance") {
        records = await api("/complaints/maintenance/my-tasks");
        list = Array.isArray(records)
            ? records
            : (records.tasks || records.complaints || []);

        $("stats").innerHTML = statCard("My Tasks", list.length);
        $("recentComplaints").innerHTML = makeTable(list);

    } else {
        records = await api("/complaints/admin/all");
        list = Array.isArray(records)
            ? records
            : (records.complaints || records.tasks || []);

        $("stats").innerHTML = statCard("Total Complaints", list.length);
        $("recentComplaints").innerHTML = makeTable(list);
    }
}
function statCard(title, number) {
    return `<div class="stat-card"><small>${title}</small>
            <h2>${number}</h2></div>`;
}
function formatCellValue(key, value) {
    if (value === null || value === undefined) return "-";

    if (
        (key === "created_at" || key === "assigned_at") &&
        typeof value === "string"
    ) {
        const date = new Date(value);

        if (!isNaN(date.getTime())) {
            return date.toLocaleString("en-IN", {
                day: "2-digit",
                month: "short",
                year: "numeric",
                hour: "2-digit",
                minute: "2-digit",
                hour12: true
            });
        }
    }

    return String(value);
}


function makeTable(records) {
    if (!records.length) return "<p>No records found.</p>";

    const keys = Object.keys(records[0]);
    const columns = keys.slice(0, 8);

    return `<table>
        <thead>
            <tr>
                ${columns.map(key =>
                    `<th>${escapeHTML(key.replaceAll("_", " "))}</th>`
                ).join("")}
            </tr>
        </thead>
        <tbody>
            ${records.map(record => `
                <tr>
                    ${columns.map(key =>
                        `<td>${escapeHTML(formatCellValue(key, record[key]))}</td>`
                    ).join("")}
                </tr>
            `).join("")}
        </tbody>
    </table>`;
}

function escapeHTML(value) {
    return String(value).replace(/[&<>"']/g, char => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;",
        '"': "&quot;", "'": "&#39;"
    })[char]);
}

$("complaintForm").addEventListener("submit", async event => {
    event.preventDefault();

    const formData = new FormData(event.target);

    try {
        const result = await api("/complaints/create", {
            method: "POST",
            body: formData
        });

        $("complaintResult").innerHTML =
            `<p class="insight-item">Complaint registered successfully!<br>
            Complaint ID: ${escapeHTML(result.complaint_id ?? "-")}<br>
            AI Category: ${escapeHTML(result.category ?? "-")}<br>
            Severity: ${escapeHTML(result.severity ?? "-")}<br>
            Suggested Deadline: ${escapeHTML(result.suggested_deadline_days ?? "-")} days</p>`;

        event.target.reset();
    } catch (error) {
        $("complaintResult").textContent = error.message;
    }
});

async function loadComplaints() {
    const path = currentRole === "student" || currentRole === "teacher"
        ? "/complaints/my-complaints"
        : "/complaints/admin/all";

    const records = await api(path);
    const list = Array.isArray(records) ? records : (records?.complaints || []);

    // Show latest complaint first
    list.sort((a, b) => Number(b.complaint_id) - Number(a.complaint_id));

    $("complaintList").innerHTML = makeComplaintTable(list);
}

function makeComplaintTable(records) {
    if (!records.length) return "<p>No complaints found.</p>";

   const columns = [
    "complaint_id",
    "complaint_title",
    "category",
    "severity",
    "status",
    "created_at",
    "deadline"
];

    return `<table>
        <thead>
            <tr>${columns.map(key =>
                `<th>${escapeHTML(key.replaceAll("_", " "))}</th>`
            ).join("")}</tr>
        </thead>
        <tbody>
            ${records.map(record => `
                <tr>
                    ${columns.map(key => {
                        const value = record[key] ?? "-";
                        return `<td>${escapeHTML(formatCellValue(key, record[key] ?? "-"))}</td>`
                    }).join("")}
                </tr>
            `).join("")}
        </tbody>
    </table>`;
}

$("chatForm").addEventListener("submit", async event => {
    event.preventDefault();

    const question = $("chatQuestion").value.trim();
    if (!question) return;

    $("chatMessages").innerHTML +=
        `<div class="user-message">${escapeHTML(question)}</div>`;
    $("chatQuestion").value = "";

    try {
        const form = new FormData();
        form.append("question", question);

        const result = await api("/complaints/chatbot", {
            method: "POST",
            body: form
        });

        $("chatMessages").innerHTML +=
            `<div class="bot-message">${escapeHTML(result.answer)}</div>`;
    } catch (error) {
        $("chatMessages").innerHTML +=
            `<div class="bot-message">${escapeHTML(error.message)}</div>`;
    }

    $("chatMessages").scrollTop = $("chatMessages").scrollHeight;
});

$("assignForm").addEventListener("submit", async event => {
    event.preventDefault();

    try {
        const form = new FormData(event.target);
        await api("/complaints/admin/assign", {
            method: "POST",
            body: form
        });
        showMessage("assignMessage", "Task assigned successfully!", true);
        event.target.reset();
    } catch (error) {
        showMessage("assignMessage", error.message);
    }
});

async function loadTasks() {
    const records = await api("/complaints/maintenance/my-tasks");
    const list = Array.isArray(records) ? records : records.tasks || [];

    $("taskList").innerHTML = list.map(task => `
        <div class="insight-item">
            <strong>Task ID: ${escapeHTML(task.task_id)}</strong>
            <p>Complaint: ${escapeHTML(task.complaint_id)}</p>
            <p>${escapeHTML(task.task_description || "")}</p>
            <form onsubmit="updateTask(event, ${Number(task.task_id)})">
                <select name="task_status">
                    <option value="in_progress">In Progress</option>
                    <option value="completed">Completed</option>
                </select>
                <label>Resolution Photograph (required for completion)</label>
                <input name="photo" type="file" accept="image/*">
                <button class="primary-btn">Update Task</button>
            </form>
        </div>
    `).join("") || "<p>No assigned tasks.</p>";
}

async function updateTask(event, taskId) {
    event.preventDefault();

    const form = new FormData(event.target);
    form.append("task_id", taskId);

    try {
        await api("/complaints/maintenance/update-task", {
            method: "POST",
            body: form
        });
        alert("Task updated successfully!");
        await loadTasks();
    } catch (error) {
        alert(error.message);
    }
}

$("verifyForm").addEventListener("submit", async event => {
    event.preventDefault();

    try {
        const form = new FormData(event.target);
        await api("/complaints/admin/verify-task", {
            method: "POST",
            body: form
        });
        showMessage("verifyMessage", "Verification submitted successfully!", true);
        event.target.reset();
    } catch (error) {
        showMessage("verifyMessage", error.message);
    }
});

async function loadInsights() {
    const data = await api("/complaints/admin/insights");

    $("insightContent").innerHTML = `
        <div class="stats-grid">
            ${statCard("Total Complaints", data.total_complaints)}
            ${statCard("Resolved", data.resolved_complaints)}
            ${statCard("Unresolved", data.unresolved_complaints)}
        </div>
        <h3>Complaints by Category</h3>
        ${data.complaints_by_category.map(item =>
            `<div class="insight-item">${escapeHTML(item.category)}:
            <strong>${escapeHTML(item.total)}</strong></div>`
        ).join("")}
        <h3 style="margin-top:20px">Frequently Reported Locations</h3>
        ${data.frequently_reported_locations.map(item =>
            `<div class="insight-item">${escapeHTML(item.location)}:
            <strong>${escapeHTML(item.total)}</strong></div>`
        ).join("")}
    `;
}

function logout() {
    token = "";
    currentUser = {};
    currentRole = "";
    $("appPage").classList.add("hidden");
    $("loginPage").classList.remove("hidden");
    $("loginForm").reset();
}