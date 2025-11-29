# SMS Platform (Multi-Tenant)

A streamlined, role-based SMS platform for hospitals and clinics. It enables each hospital (tenant) to manage recipients, organize staff users, and send one-way broadcast SMS notifications—securely and with clear audit trails.

---

## What It Does

- **Multi-tenant isolation**: Each hospital’s data (recipients, messages, staff) is siloed.
- **Broadcast messaging**: Send one-way SMS notifications to patients and staff.
- **Recipient management**: Add/search/filter contacts and organize them into groups/lists.
- **Staff management**: Create and manage users with scoped permissions.
- **Activity logs**: Track who did what and when for accountability.
- **Responsive UI**: Clean, mobile-friendly interface for day-to-day operations.

---

## Requirements

### System
- OS: Windows 10/11, Ubuntu 20.04+ or macOS 12+
- CPU/RAM: Any modern 64-bit machine with ≥4 GB RAM
- Browser: Latest Chrome/Firefox/Edge/Safari

### Runtime
- Python **3.10+**
- `pip` (Python package manager)
- (Optional) **virtualenv** or **pyenv** for isolated environments

### Data & Caching
- **PostgreSQL 13+** (primary database)
- (Optional) **Redis 6+** for background tasks, rate-limiting, or queuing (if configured)

### Messaging Provider
- Active account with an **SMS Gateway** (e.g., Africa’s Talking, Twilio, or your preferred provider)
- Valid **API credentials** and **Sender ID/Short Code** (as required by your gateway and local regulations)

### Configuration
- Ability to set environment variables for:
  - Database connection (e.g., `DATABASE_URL`)
  - SMS gateway credentials (e.g., `SMS_API_KEY`, `SMS_API_SECRET`, `SMS_SENDER_ID`)
- Network access from the server to the SMS gateway endpoints

### (Optional) Frontend Tooling
- **Node.js 18+** and **npm**/**pnpm** if you plan to build assets locally (not required for basic usage)

---

## Screenshots
### Dashboard
![Dashboard](./images/dashboard.png)

### Send SMS
![Send SMS](./images/send-sms.png)

### Recipients
![Recipients List](./images/receipients.png)

![Recipient Details](./images/recepients2.png)

### Logs
![Logs](./images/logs.png)

### Staff
![Staff](./images/staff.png)
