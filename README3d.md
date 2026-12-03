from pathlib import Path

# Project folder
project_folder = (
    Path.home()
    / "OneDrive"
    / "Desktop"
    / "WEBSITE_PEMBAYARAN_KOS"
)

# Professional GitHub documentation
readme_content = """# Copyright Ledger

## Digital Media Protection System

![Python](https://img.shields.io/badge/Python-3.13-blue)
![Streamlit](https://img.shields.io/badge/Streamlit-1.51.0-red)
![NumPy](https://img.shields.io/badge/NumPy-2.2.6-blue)
![Pandas](https://img.shields.io/badge/Pandas-2.2.3-green)
![Version](https://img.shields.io/badge/Version-3.6-brightgreen)

## 1. Project Overview

Copyright Ledger is a web-based digital media protection
prototype developed using Python and Streamlit.

The system implements SHA-256 digital fingerprinting,
unique registration identifiers, blockchain simulation,
copyright verification, digital certificates, data
analytics, reporting, and automated functional testing.

This application was developed as an academic software
engineering project.

## 2. Project Objectives

- Develop a structured copyright registration system.
- Generate SHA-256 digital fingerprints.
- Prevent duplicate registration of identical files.
- Implement digital media verification.
- Develop a simulated blockchain structure.
- Detect selected blockchain integrity violations.
- Generate PDF certificates and QR Codes.
- Provide data export and reporting functionality.
- Evaluate system functionality through automated tests.
- Deploy the application through Streamlit Community Cloud.

## 3. Main System Features

| No. | Feature |
|---|---|
| 1 | Modern Dashboard |
| 2 | Copyright Registration |
| 3 | Registration Records |
| 4 | Media Category and File Upload |
| 5 | SHA-256 Digital Fingerprint |
| 6 | Duplicate Registration Prevention |
| 7 | Multi-Page Navigation |
| 8 | Copyright Verification |
| 9 | Search, Filter and Sorting |
| 10 | Blockchain Simulation |
| 11 | Blockchain Explorer |
| 12 | Blockchain Integrity Validation |
| 13 | Safe Tampering Simulation |
| 14 | PDF Copyright Certificate |
| 15 | QR Code Generation |
| 16 | CSV Data Export |
| 17 | Excel Data Export |
| 18 | JSON Data Export |
| 19 | PDF Report Generation |
| 20 | Automated Functional Testing |
| 21 | System Diagnostics |

## 4. Application Pages

1. Dashboard
2. Register Copyright
3. Registration Records
4. Verify Copyright
5. Blockchain Explorer
6. Blockchain Integrity
7. Copyright Certificate
8. Data Export and Reporting
9. System Testing and Diagnostics
10. About System

## 5. Technology Stack

| Technology | Version |
|---|---|
| Python | 3.13 |
| Streamlit | 1.51.0 |
| NumPy | 2.2.6 |
| Pandas | 2.2.3 |
| ReportLab | 4.4.4 |
| QRCode | 8.2 |
| Pillow | 11.3.0 |
| OpenPyXL | 3.1.5 |

## 6. System Architecture

```mermaid
flowchart TD
    A[User Interface] --> B[Copyright Registration]
    B --> C[Digital Media Upload]
    C --> D[SHA-256 Fingerprinting]
    D --> E{Duplicate File?}
    E -->|Yes| F[Reject Registration]
    E -->|No| G[Generate Registration UUID]
    G --> H[Create Blockchain Block]
    H --> I[Session State Storage]
    I --> J[Copyright Verification]
    I --> K[Blockchain Explorer]
    I --> L[Integrity Validation]
    I --> M[PDF Certificate and QR Code]
    I --> N[Data Export and Reporting]
    I --> O[Dashboard Analytics]
    P[Synthetic Testing Data] --> Q[Automated Testing]
    Q --> R[Testing Report]
```

## 7. Repository Structure

```text
copyright-ledger-final/
    digital-1.py
    requirements.txt
    .gitignore
    README.md
```

## 8. Installation Instructions

Install Python 3.13.

Create a virtual environment:

```powershell
py -3.13 -m venv .venv313
```

Install the required libraries:

```powershell
.venv313/Scripts/python.exe -m pip install -r requirements.txt
```

Check dependency compatibility:

```powershell
.venv313/Scripts/python.exe -m pip check
```

Run the application:

```powershell
.venv313/Scripts/python.exe -m streamlit run digital-1.py
```

Open the application:

http://localhost:8501

## 9. System Testing and Validation

The application includes automated functional testing
and system diagnostics.

The testing methodology evaluates:

- SHA-256 fingerprint accuracy.
- Duplicate registration detection.
- Registration UUID generation.
- Genesis Block validation.
- Blockchain integrity.
- Previous and current block hashes.
- Safe tampering detection.
- PDF certificate generation.
- QR Code generation.
- CSV export.
- Excel export.
- JSON export.
- PDF report generation.
- Original registration data protection.
- Original blockchain protection.

Actual testing results are available through the
System Testing and Diagnostics page.

Manual interface testing and cloud deployment
validation are also required.

## 10. Data Security and Integrity

The application uses SHA-256 cryptographic hashing
to generate digital file fingerprints and link
registration blocks.

Blockchain integrity validation recalculates block
hashes and checks previous hash references.

Tampering simulations use independent copies of
the blockchain to protect original registration data.

## 11. System Limitations

- Data is stored temporarily using Streamlit session state.
- No permanent database is implemented.
- Data may be lost when the application session ends.
- Registration records are not shared between sessions.
- The blockchain is a centralized simulation.
- Distributed consensus is not implemented.
- Duplicate detection identifies exact file matches.
- Certificates do not establish legal copyright ownership.
- QR Codes contain certificate metadata.
- Automated testing does not guarantee complete security.

## 12. Development Roadmap

| Step | Development Stage |
|---|---|
| 01 | Development Environment |
| 02 | Python Initialization |
| 03 | Streamlit Initialization |
| 04 | Copyright Registration |
| 05 | Registration Records |
| 06 | Media Category and File Upload |
| 07 | SHA-256 Digital Fingerprint |
| 08 | Duplicate Registration Prevention |
| 09 | Multi-Page Navigation |
| 10 | Copyright Verification |
| 11 | Search, Filter and Sorting |
| 12 | Blockchain Simulation |
| 13 | Blockchain Explorer |
| 14 | Blockchain Integrity and Safe Tampering |
| 15 | PDF Certificate and QR Code |
| 16 | Data Export and Reporting |
| 17 | Modern UI and Dashboard Enhancement |
| 18 | System Testing and Final Validation |
| 19 | GitHub Repository Preparation |
| 20 | Streamlit Cloud Deployment |

## 13. Deployment Configuration

| Parameter | Configuration |
|---|---|
| Platform | Streamlit Community Cloud |
| Repository | copyright-ledger-final |
| Branch | main |
| Main File | digital-1.py |
| Python Version | 3.13 |
| Dependency File | requirements.txt |
| Database | None |
| Storage | Streamlit Session State |
| Deployment Status | Pending STEP 20 |

## 14. Technical References

1. National Institute of Standards and Technology.
   Secure Hash Standard, FIPS PUB 180-4.
   https://doi.org/10.6028/NIST.FIPS.180-4

2. Python Software Foundation.
   Python 3.13 Documentation.
   https://docs.python.org/3.13/

3. Streamlit Documentation.
   https://docs.streamlit.io/

4. NumPy Documentation.
   https://numpy.org/doc/

5. Pandas Documentation.
   https://pandas.pydata.org/docs/

6. GitHub Documentation.
   https://docs.github.com/

7. ReportLab Documentation.
   https://docs.reportlab.com/

8. OpenPyXL Documentation.
   https://openpyxl.readthedocs.io/

## 15. Project Information

**Project Name:** Copyright Ledger

**System:** Digital Media Protection System

**Version:** 3.6

**Project Type:** Academic Software Engineering Project

**Development Year:** 2026

**Purpose:** Educational and Research Demonstration

---

Copyright Ledger - Digital Media Protection System

This application is an academic prototype and is not
an official copyright registration authority.
"""

# Check project folder
if not project_folder.is_dir():
    raise FileNotFoundError(
        f"Project folder not found: {project_folder}"
    )

# Create README.md
file_path = project_folder / "README.md"

file_path.write_text(
    readme_content,
    encoding="utf-8"
)

print("=" * 55)
print("COPYRIGHT LEDGER")
print("STEP 19 - README Generator")
print("=" * 55)
print("STATUS: SUCCESS")
print("File created: README.md")
print("Location:", file_path)
print("=" * 55)
print("Professional documentation completed.")
print("Ready for GitHub upload!")
