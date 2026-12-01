# CivicPulse — Public Grievance Classification & Resolution System

A Django + Machine Learning web application where citizens submit public grievances, a trained **TF-IDF + Logistic Regression** model classifies each complaint into one of 8 departments, keyword rules triage priority (`Low` / `Medium` / `High` / `Urgent`), and department officers resolve issues with SLA tracking and citizen feedback.

## Features
- **ML Auto-Classification & Routing:** TF-IDF bigrams + Logistic Regression trained on 1,200 balanced samples across 8 categories (`Water`, `Electricity`, `Roads`, `Sanitation`, `Health`, `Police`, `Education`, `Other`), with a `< 50%` confidence safety net routing ambiguous items to the Admin **Unclassified Queue**.
- **Priority & SLA Triage:** Rule-based keyword priority (`Urgent`, `High`, `Medium`, `Low`), category-specific SLA deadlines, and overdue highlighting.
- **Least-Loaded Auto-Assignment & Duplicate Detection:** Automatically assigns routed complaints to the least-loaded officer in that department and flags potential duplicates using TF-IDF cosine similarity.
- **Role-Based Portals:**
  - **Citizen:** Register/login, submit complaints (with optional photo), view AI confidence bar & status timeline, public tracking by ID (`GRV-00001`), and post-resolution star rating.
  - **Officer:** Department-isolated queue, filters, status updates with remarks, email notifications (console backend), and citizen rating summary.
  - **Admin:** Analytics dashboard with Chart.js (category doughnut, timeline, department workload), Unclassified Queue manual routing, department/officer management, and CSV export.
- **UI:** Tailwind CSS + DaisyUI (`civiclight` / `civicdark` themes), toast notifications, Bootstrap Icons.

## Quick Setup
```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_data
python manage.py runserver
```

## Demo Accounts
| Role | Username | Password |
|---|---|---|
| Citizen | `citizen1` | `citizen123` |
| Officer (Water) | `officer_water` | `officer123` |
| Admin | `admin` | `admin123` |

## Tests
```bash
python manage.py test complaints
```
