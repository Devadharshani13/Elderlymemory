# Elder Health Memory

**An IoT-enabled elderly healthcare assistance system for medication reminders, caregiver coordination, and wellbeing support.**

Elder Health Memory combines a web-based care platform with an ESP32-S3 reminder device. Caretakers can manage patient profiles, medication schedules, approved voice reminders, and care information through the web application. The hardware device communicates with the backend over HTTPS to receive its configuration and medication schedule, display reminders, and send device events.

> **Prototype status:** The repository contains the web application, backend, ESP32-S3 firmware, and a hardware simulator. Physical validation of every peripheral and end-to-end deployment must be completed on the actual device. Do not interpret the presence of firmware support as proof that every component has been wired or tested.
> **Software Link:** https://elder-health-memory-99f49.web.app/login

---
![image_alt](https://github.com/Devadharshani13/Elderlymemory/blob/main/ss%20of%203%20dashboard/patient.png?raw=true)
![image_alt](https://github.com/Devadharshani13/Elderlymemory/blob/main/ss%20of%203%20dashboard/Caretaker.png?raw=true)
![image_alt](https://github.com/Devadharshani13/Elderlymemory/blob/main/ss%20of%203%20dashboard/Guardian.png?raw=true)

---
## Contents

- [Key features](#key-features)
- [System architecture](#system-architecture)
- [Hardware components](#hardware-components)
- [Hardware connections](#hardware-connections)
- [Software technology stack](#software-technology-stack)
- [Repository structure](#repository-structure)
- [How the system works](#how-the-system-works)
- [Getting started](#getting-started)
- [Connecting the ESP32-S3 device](#connecting-the-esp32-s3-device)
- [Firebase integration](#firebase-integration)
- [Offline operation](#offline-operation)
- [Security and safety](#security-and-safety)
- [Testing and validation](#testing-and-validation)
- [Known limitations](#known-limitations)
- [Future enhancements](#future-enhancements)

---

## Key features

### 1. Medication management
- Caretakers can create and manage patient medication schedules.
- The backend stores medication and dose information.
- The ESP32-S3 device retrieves its assigned configuration and upcoming doses.
- The device can display reminders and provide physical **OK** and **LATER** button inputs.
- Device events are not treated as proof that a patient swallowed medication. Dose confirmation remains a separate application-level process.

### 2. IoT medication reminder device
- ESP32-S3 microcontroller with Wi-Fi connectivity.
- OLED display for device status and reminder information.
- Physical buttons for reminder interaction.
- Firmware support for a real-time clock, status LED, and I2S audio output.
- HTTPS communication with the backend.
- Local event queue for temporary network outages.

### 3. Care team web platform
- Separate caretaker, guardian, and patient experiences.
- Patient and care-team management.
- Medication and dose-history views.
- Device registration and pairing workflows.
- Alerts and care-related information.

### 4. Family voice reminders
- A family member or caretaker can record a voice reminder through the browser.
- Recordings require caretaker approval before use.
- The backend processes approved recordings into the device audio format.
- Firmware includes support for downloading/caching and playing audio clips. Physical audio playback must be validated on the assembled hardware.

### 5. Prescription assistance
- A caretaker can provide a cropped medicine-name image.
- The CRNN-based OCR component returns possible medicine-name suggestions.
- Suggestions must be checked and confirmed by a caretaker; OCR does not prescribe medicines or independently change a treatment plan.

### 6. Wellbeing support
- Mood check-ins and journal entries.
- Breathing activity.
- Help-request functionality.
- Rule-based wellbeing prompts. These features are supportive and are not medical diagnosis or emergency medical services.

---

## System architecture

```text
                 CARETAKER / GUARDIAN / PATIENT
                              |
                              v
                 React Web Application
                              |
                         HTTPS / API
                              |
                              v
                    FastAPI Backend
                     /      |      \
                    v       v       v
                 MongoDB  OCR/Voice  Optional Firebase
                              |
                              |
                    Device REST API
                              |
                         HTTPS / Wi-Fi
                              |
                              v
                       ESP32-S3 Device
                    /       |        \
                   v        v         v
                OLED     Buttons    Audio output
                   |
              RTC (optional)
```

**Important integration detail:** The ESP32-S3 firmware communicates with the FastAPI backend over HTTPS. It does not connect directly to Firebase. Firebase Realtime Database is an optional server-side mailbox/bridge used by the backend. Therefore, the device must be configured with the deployed **backend API base URL**, not the Firebase database URL.

---

## Hardware components

| Component | Purpose | Implementation notes |
|---|---|---|
| ESP32-S3 development board | Main controller and Wi-Fi communication | Exact board/module and flash capacity should be confirmed |
| SSD1306 128×64 OLED | Displays device status and reminders | I2C, address `0x3C` |
| OK button | Reminder interaction | Firmware pin configured as GPIO 4 |
| LATER button | Reminder interaction / snooze | Firmware pin configured as GPIO 5 |
| Status LED | Visual device status | Firmware pin configured as GPIO 6 |
| MAX98357A I2S amplifier | Audio output for voice reminders | I2S pins configured in firmware |
| Speaker | Plays audio through the amplifier | Select a speaker compatible with the amplifier and its power arrangement |
| DS3231 RTC module | Maintains time | Optional; shared I2C bus, address `0x68` |

### Hardware connections

The following pin assignments are taken from the firmware configuration. Verify them against the actual board and wiring before powering the circuit.

| Module / signal | ESP32-S3 GPIO or connection |
|---|---:|
| OLED SDA | GPIO 8 |
| OLED SCL | GPIO 9 |
| OK button | GPIO 4 |
| LATER button | GPIO 5 |
| Status LED | GPIO 6 |
| MAX98357A BCLK | GPIO 15 |
| MAX98357A LRC / WS | GPIO 16 |
| MAX98357A DIN | GPIO 17 |
| MAX98357A SD | 3.3 V, as specified by firmware configuration |
| DS3231 SDA / SCL | Shared I2C bus with OLED |

**Wiring notes**
- The buttons use `INPUT_PULLUP` in firmware. Confirm the physical button wiring matches this logic.
- The LED is configured as active HIGH and should use an appropriate current-limiting resistor (firmware notes specify 220–330 Ω).
- The OLED and optional DS3231 share the I2C bus.
- Confirm common ground and the power requirements of every module.
- Do not connect a speaker directly to an ESP32 GPIO; use the audio amplifier module.
- Battery ADC support is disabled in the current firmware configuration. Do not claim battery monitoring or battery-life performance.

---

## Software technology stack

| Layer | Technologies |
|---|---|
| Frontend | React 18, Vite, Tailwind CSS, React Router, TanStack Query |
| Backend | Python 3.11, FastAPI |
| Database | MongoDB with Beanie ODM |
| Authentication | JWT, Argon2id password hashing |
| IoT communication | HTTPS REST API |
| Hardware firmware | Arduino framework / ESP32-S3, C++ |
| Display | SSD1306 OLED |
| Audio | MAX98357A I2S amplifier and WAV playback support |
| Timekeeping | DS3231 RTC support |
| Optional cloud messaging | Firebase Realtime Database, bridged by backend |
| OCR | CRNN model with NumPy inference implementation |
| Testing support | Pytest, Vitest, simulator and end-to-end scripts |

---

## Repository structure

```text
ElderHealthMemory-Hardware/
├── frontend/                  # React web application
├── backend/                   # FastAPI backend and API routes
├── firmware/
│   └── ElderHealthMemory_ESP32S3/
│       ├── README.md          # Firmware-specific setup and operation
│       └── ...                # ESP32-S3 firmware source/configuration
├── simulator/                 # Python device simulator
├── docs/                      # Project and integration documentation
├── firebase/                  # Firebase rules / emulator-related files
└── README.md
```

Folder names and contents may evolve. Refer to the current repository for the exact file list.

---

## How the system works

1. **Caretaker setup:** The caretaker creates or manages the patient profile and enters the medication schedule in the web application.
2. **Device registration and pairing:** The ESP32-S3 device is registered and paired with the appropriate patient/device account using the backend's device workflow.
3. **Configuration sync:** The device securely requests its configuration and upcoming doses from the backend.
4. **Reminder:** At the scheduled time, the firmware reminder engine presents the reminder on the OLED and can use the configured audio system when available.
5. **Physical interaction:** The patient can use the OK or LATER button. The firmware records the corresponding device event.
6. **Event synchronization:** Events are sent to the backend. If the network is unavailable, the firmware can queue events locally and attempt synchronization later.
7. **Care-team visibility:** The web platform displays the device and dose information according to backend rules.

A button press is a device interaction, not medical proof of ingestion. The backend deliberately does not allow a device event to independently mark a dose as taken or skipped.

---

## Getting started

### Prerequisites

Install the following tools before starting local development:

- Python 3.11
- Node.js and npm
- MongoDB (local installation or an accessible MongoDB deployment)
- Git
- Arduino IDE or the supported ESP32-S3 firmware build environment for hardware work

### 1. Clone the repository

```bash
git clone https://github.com/Devadharshani13/Elderlymemory
cd ElderHealthMemory-Hardware
```

### 2. Configure the backend

In Windows PowerShell:

```powershell
Copy-Item backend/.env.example backend/.env
```

Edit `backend/.env` and set at least the required local values, including a valid MongoDB connection string and a long, unique JWT secret.

Example development values (change the secret; do not use this example in production):

```env
APP_ENV=development
LOG_LEVEL=INFO
MONGODB_URI=mongodb://127.0.0.1:27017
MONGODB_DB=elder_health_memory
JWT_SECRET=replace-with-a-long-random-secret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_MINUTES=15
REFRESH_TOKEN_DAYS=7
COOKIE_SECURE=false
COOKIE_SAMESITE=lax
CORS_ORIGINS=http://localhost:5173
FIREBASE_ENABLED=false
```

Install backend dependencies using the dependency file present in the `backend` directory. For a previously created Windows virtual environment, the backend can be started with:

```powershell
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --app-dir backend
```

If the virtual environment does not exist, create it and install the backend's declared requirements first. Keep the terminal running.

### 3. Configure and start the frontend

In a second PowerShell terminal:

```powershell
cd frontend
npm install
npm run dev
```

The frontend development server is normally available at:

```text
http://localhost:5173
```

The frontend's `.env.example` documents `VITE_API_BASE_URL` and `VITE_DEV_API_PROXY`. Follow the current frontend configuration and set the API URL/proxy to match the backend address when required.

### 4. Check the local application

- Confirm MongoDB is running and the backend starts without environment/configuration errors.
- Confirm the frontend can reach the backend.
- Use the application's available authentication and role workflows.
- Use the simulator before attempting hardware integration if the physical board is not ready.

---

## Connecting the ESP32-S3 device

Read the firmware-specific guide before building or flashing:

[`firmware/ElderHealthMemory_ESP32S3/README.md`](firmware/ElderHealthMemory_ESP32S3/README.md)

At a high level:

1. Confirm the board model and available flash capacity.
2. Check the OLED, buttons, LED, amplifier, speaker, and optional RTC wiring against the firmware configuration.
3. Open the ESP32-S3 firmware in the supported Arduino/ESP32 environment.
4. Configure Wi-Fi credentials and the backend server URL using the firmware's documented configuration method.
5. Set the server URL to the deployed FastAPI backend's base URL. Do not enter the Firebase database URL here.
6. Build and flash the firmware.
7. Register and pair the device through the backend workflow.
8. Check serial output and the OLED for startup, network, pairing, and synchronization status.
9. Test each peripheral individually, then test the complete reminder workflow.
10. Verify that queued events synchronize after a controlled network interruption.

Do not publish Wi-Fi passwords, device tokens, pairing secrets, JWT secrets, or Firebase service-account credentials in source control, screenshots, or public issue reports.

### Firmware behavior configured in the project

The firmware includes support for pairing, HTTPS synchronization, reminder handling, an offline event queue, OLED UI, buttons, RTC integration, WAV caching/playback, and a serial CLI.

Configuration notes include:
- Synchronization interval: 60 seconds.
- Heartbeat interval: 5 minutes.
- Pairing/claim polling: 10 seconds.
- Clock resynchronization: 6 hours.
- Maximum queued events: 200.
- Button debounce: 35 ms.
- Long-hold behavior: 2 seconds for snooze; both buttons held for 5 seconds for factory reset.

These are firmware configuration values, not measured hardware performance results.

---

## Firebase integration

Firebase Realtime Database is optional. The backend can use it as a mailbox/bridge; the ESP32-S3 device still communicates with the backend over HTTPS.

For Firebase setup, refer to the project's `docs/FIREBASE_SETUP.md` documentation.

The backend environment template includes settings such as:

```env
FIREBASE_ENABLED=false
FIREBASE_PROJECT_ID=your-firebase-project-id
FIREBASE_DATABASE_URL=https://your-firebase-project-id-default-rtdb.your-region.firebasedatabase.app
FIREBASE_CREDENTIALS_FILE=C:/secrets/ehm-firebase-admin.json
FIREBASE_WEB_API_KEY=your-firebase-web-api-key
FIREBASE_SYNC_INTERVAL_SECONDS=5
```

Only enable Firebase after the project, database, credentials, and security rules have been configured correctly. Store the service-account JSON outside the repository and point `FIREBASE_CREDENTIALS_FILE` to its secure location. Never commit credentials.

**Deployment note:** Firebase emulator/rules tests are present in the project, but live Firebase deployment and end-to-end production synchronization must be verified separately.

---

## Offline operation

The firmware is designed to retain relevant device state and queue events when connectivity is temporarily unavailable. When the network becomes available again, the device can attempt to synchronize queued events with the backend.

The backend also applies dose-status rules so that an offline device does not cause an overdue dose to be incorrectly treated as confirmed. An overdue dose may remain **Unknown** until the backend receives the required synchronization information.

Offline behavior should be tested on the physical device. Simulator support is not a substitute for physical validation.

---

## Security and safety

The project includes security controls such as:

- Argon2id password hashing.
- Short-lived JWT access tokens and hashed refresh-token storage.
- Login throttling and audit logging.
- Device tokens stored as hashes by the backend.
- Time-limited HMAC-based device pairing codes.
- Device revocation and rate limiting.
- HTTPS-based device communication.

Before public or production deployment:
- Use strong, unique secrets and secure environment variables.
- Configure production CORS and secure cookies.
- Confirm TLS certificate validation on the physical device.
- Review Firebase database rules and service-account permissions.
- Keep dependencies and firmware libraries updated.
- Perform physical electrical and enclosure safety checks.

**Health disclaimer:** Elder Health Memory is a supportive reminder and care-coordination prototype. It does not diagnose conditions, prescribe medication, or replace a clinician, pharmacist, caregiver, or emergency service.

---

## Testing and validation

The repository includes backend/frontend tests, simulator tests, and end-to-end test scripts. Historical phase reports record successful test runs, but those historical results should not be represented as a fresh test run of every current repository revision.

Recommended physical validation checklist:

- [ ] ESP32-S3 boots reliably.
- [ ] OLED displays readable status and reminders.
- [ ] OK and LATER buttons register correctly.
- [ ] LED status behavior is correct.
- [ ] RTC timekeeping is checked, if the RTC is installed.
- [ ] Audio output is checked, if the amplifier and speaker are installed.
- [ ] Device pairs with the intended patient/account.
- [ ] Device retrieves the correct configuration and schedule.
- [ ] Reminder behavior is checked against a controlled test schedule.
- [ ] Network interruption and event-queue recovery are tested.
- [ ] Backend receives device heartbeat and events.
- [ ] Firebase live synchronization is tested separately if Firebase is enabled.

Record actual test date, hardware revision, firmware version, test conditions, and results. Do not report unmeasured latency, battery life, RTC accuracy, reconnect time, or reliability figures.

---

## Known limitations

- Physical validation of all peripherals and complete end-to-end operation is still required.
- The exact ESP32-S3 module and flash capacity must be confirmed. Firmware voice-cache capacity depends on available flash.
- Battery ADC support is disabled in the current configuration; battery monitoring and battery-life claims are not supported.
- Live Firebase synchronization has not been established by emulator tests alone.
- OCR is an assistance feature and requires caretaker confirmation.
- The device cannot prove that medication was swallowed.
- No clinical validation or patient-outcome study is claimed.

---

## Future enhancements

- Complete and document physical hardware validation.
- Improve multilingual and accessible voice reminders.
- Improve OCR performance across varied prescription images and handwriting.
- Add validated battery monitoring and power management.
- Add caregiver-focused analytics and reporting.
- Explore additional sensors and integrations after safety and privacy review.
- Conduct usability testing with appropriate consent and supervision.

---

## Project repository

GitHub: https://github.com/Devadharshani13/Elderlymemory

For hardware-specific build instructions, pin configuration, and firmware operation, always consult the firmware README in the repository.
