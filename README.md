# 🎟️ PBIS Store

A full-stack Django web application designed for school-based reward programs. The PBIS Store allows teachers to register homeroom rosters, automatically generate anonymous student login accounts, manage student ticket balances, and let students spend tickets in a controlled online store.

Admins can manage store categories, item inventory, orders, student purchases, order statuses, and archived order summaries.

---

## 📌 Project Overview

The PBIS Store is built to support school reward systems where students earn tickets and redeem them for approved store items.

Instead of storing student names or student ID numbers, the system uses anonymous roster-based accounts.

Example student account format:

```text
oliver01
oliver02
oliver03
```

Each account is connected to:

```text
Teacher Last Name
Roster Number
Grade Level
Hallway
Ticket Balance
```

This keeps the system simple, organized, and privacy-conscious.

---

## 🚀 Core Features

### 👩‍🏫 Teacher Features

Teachers can:

- Register their homeroom roster
- Create a teacher login account
- Automatically generate student usernames and passwords
- View their roster dashboard
- Print student login sheets
- Add students to their roster
- Remove/deactivate student accounts
- Update student ticket balances
- Reset their password if forgotten

---

### 🎓 Student Features

Students can:

- Access the store from the homepage
- Log in using their generated username and password
- View their current ticket balance
- Browse available store items by category
- Select item quantities
- See live order total before submitting
- See remaining tickets update in real time
- Only submit orders they can afford
- Receive confirmation after placing an order

---

### 🛒 Store Features

Admins can create store categories such as:

```text
Chips
Small Candy
Drinks
School Supplies
Special Rewards
```

Each category controls the ticket cost.

Example:

```text
Category: Chips
Ticket Cost: 5

Items:
- Takis
- Doritos
- Cheetos
```

Each individual item can have:

- Name
- Details
- Image
- Inventory count
- Active/inactive status

---

### 🧑‍💼 Admin Features

Admins can:

- Add store categories
- Add items under each category
- Upload item images
- Update inventory
- View all orders
- Filter orders by grade level
- Filter orders by hallway
- Filter orders by teacher
- Filter orders by student
- Filter orders by order status
- Update order statuses
- Archive active orders
- View archive history
- View detailed archive summaries

---

## 🧱 Tech Stack

| Layer | Technology |
|---|---|
| Backend | Django |
| Database | SQLite locally, PostgreSQL on Render |
| Frontend | Django Templates, HTML, CSS, JavaScript |
| Auth | Django Authentication |
| Admin | Django Admin + Custom Admin Dashboard |
| Static Files | WhiteNoise |
| Deployment | Render |
| Production Server | Gunicorn |

---

## 📁 Project Structure

```text
pbis-store/
│
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
│
├── store/
│   ├── admin.py
│   ├── apps.py
│   ├── forms.py
│   ├── models.py
│   ├── services.py
│   ├── signals.py
│   ├── urls.py
│   ├── views.py
│   └── templates/
│       └── store/
│           ├── base.html
│           ├── home.html
│           ├── student_login.html
│           ├── student_store.html
│           ├── order_success.html
│           ├── teacher_login.html
│           ├── teacher_register.html
│           ├── teacher_dashboard.html
│           ├── teacher_roster_sheet.html
│           ├── teacher_ticket_manager.html
│           ├── admin_order_dashboard.html
│           ├── archive_history.html
│           ├── archive_detail.html
│           ├── teacher_password_reset_form.html
│           ├── teacher_password_reset_done.html
│           ├── teacher_password_reset_confirm.html
│           ├── teacher_password_reset_complete.html
│           ├── teacher_password_reset_email.html
│           └── teacher_password_reset_subject.txt
│
├── build.sh
├── Procfile
├── runtime.txt
├── requirements.txt
├── .gitignore
├── manage.py
└── README.md
```

---

## 🔐 Privacy Approach

This application does **not** require storing student names or student ID numbers.

Students are identified by:

```text
Teacher Last Name + Roster Number
```

Example:

```text
oliver01
oliver02
oliver03
```

The system connects each account to a teacher, grade level, hallway, and ticket balance.

---

## 👥 User Roles

### Admin

Admins manage the entire store system.

Admin users can:

- Access Django Admin
- Create categories
- Create items
- Manage inventory
- View orders
- Update order statuses
- Archive order dashboards

---

### Teacher

Teachers manage their own roster.

Teacher users can:

- Log in with email and password
- View generated student accounts
- Update ticket balances
- Add students
- Remove students
- Print roster login sheets

---

### Student

Students use generated login credentials.

Student users can:

- Log in with username and password
- View available tickets
- Shop with ticket limits
- Submit orders

---

## 🧾 Main User Flow

```text
Teacher receives private registration link
↓
Teacher registers roster
↓
System creates teacher login account
↓
System generates student usernames and passwords
↓
Teacher logs in
↓
Teacher updates student ticket balances
↓
Student logs in
↓
Student selects store items
↓
System checks ticket balance
↓
Order is submitted
↓
Admin views and processes order
↓
Admin archives dashboard when ready
```

---

## 🏫 Allowed Teacher Registration Options

The teacher registration form uses dropdowns for grade level and hallway.

### Grade Levels

```text
6th Grade
7th Grade
8th Grade
```

### Hallways

```text
Green
Orange
```

---

## 🛍️ Store Category System

Store items are organized by categories.

The category controls the ticket cost.

Example:

```text
Category: Chips
Ticket Cost: 5

Items:
- Takis
- Doritos
- Cheetos
```

```text
Category: Small Candy
Ticket Cost: 3

Items:
- Skittles
- Starburst
- Snickers
```

```text
Category: Drinks
Ticket Cost: 6

Items:
- Water
- Juice
- Gatorade
```

Each individual item controls its own image and inventory.

---

## 🎟️ Ticket Balance Rules

Students cannot spend more tickets than they have.

The frontend shows:

```text
Available Tickets
Current Order Total
Remaining Tickets
```

If the student goes over their limit:

- The submit button becomes disabled
- Quantity buttons gray out
- A warning message appears

The backend also validates ticket balance before saving the order.

---

## 📦 Order Statuses

Orders can move through these statuses:

```text
Pending
Approved
Packed
Delivered
Canceled
```

Admins can update the order status from the custom admin order dashboard.

---

## 🗃️ Archive System

Admins can archive the current active dashboard.

Archiving will:

- Save all active orders
- Save order statuses
- Save student usernames
- Save teachers
- Save grade levels
- Save hallway data
- Save item details
- Save ticket totals
- Reset the active dashboard

Archived records are not deleted.

They can be viewed later in:

```text
Archive History
Archive Detail
```

---

## 🧑‍💻 Local Development Setup

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/pbis-store.git
cd pbis-store
```

---

### 2. Create a Virtual Environment

#### Mac/Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
```

#### Windows

```bash
python -m venv .venv
.venv\Scripts\activate
```

---

### 3. Install Dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

---

### 4. Create `.env` File

Create a `.env` file in the project root.

```text
pbis-store/.env
```

Add:

```env
SECRET_KEY=your-local-secret-key
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost
```

---

### 5. Run Migrations

```bash
python manage.py makemigrations
python manage.py migrate
```

---

### 6. Create Superuser

```bash
python manage.py createsuperuser
```

---

### 7. Run the Server

```bash
python manage.py runserver
```

Open:

```text
http://127.0.0.1:8000/
```

---

## 🔑 Important Local URLs

| Page | URL |
|---|---|
| Homepage | `/` |
| Student Store | `/student/store/` |
| Student Login | `/student/login/` |
| Teacher Login | `/teacher/login/` |
| Teacher Registration | `/teacher/register/` |
| Teacher Dashboard | `/teacher/dashboard/` |
| Teacher Roster Sheet | `/teacher/roster/` |
| Teacher Ticket Manager | `/teacher/tickets/` |
| Admin Order Dashboard | `/dashboard/orders/` |
| Archive History | `/dashboard/archives/` |
| Django Admin | `/admin/` |

---

## 👩‍🏫 Teacher Registration Link

Teacher registration is intentionally hidden from the main navigation.

Send teachers the direct registration link:

```text
http://127.0.0.1:8000/teacher/register/
```

After deployment, it will look like:

```text
https://your-site-name.onrender.com/teacher/register/
```

---

## 🧪 Testing Checklist

### Admin Setup

Go to:

```text
/admin/
```

Create store categories:

```text
Chips - 5 tickets
Small Candy - 3 tickets
Drinks - 6 tickets
```

Add items under each category.

Example:

```text
Chips:
- Takis
- Doritos
- Cheetos

Small Candy:
- Skittles
- Starburst
- Snickers

Drinks:
- Water
- Juice
- Gatorade
```

Upload an image for each individual item.

---

### Teacher Test

Test the following:

```text
Teacher registration
Teacher login
Teacher dashboard
View roster
Print roster sheet
Add student
Remove student
Update ticket balances
Forgot password
```

---

### Student Test

Test the following:

```text
Student login
Ticket balance display
Live order total
Quantity buttons
Over-limit protection
Order submission
Ticket deduction
Inventory deduction
```

---

### Admin Dashboard Test

Test the following:

```text
View orders
Filter by grade
Filter by hallway
Filter by teacher
Filter by student after teacher is selected
Filter by status
Update order status
Archive active orders
View archive history
View archive details
```

---

## 🚀 Render Deployment Setup

This project is prepared for deployment on Render.

---

### Required Files

The project should include:

```text
requirements.txt
build.sh
Procfile
runtime.txt
.gitignore
```

---

### `requirements.txt`

```txt
Django>=5.2,<5.3
Pillow
gunicorn
whitenoise[brotli]
dj-database-url
psycopg[binary]
python-decouple
```

---

### `build.sh`

```bash
#!/usr/bin/env bash

set -o errexit

pip install -r requirements.txt

python manage.py collectstatic --no-input
python manage.py migrate
```

---

### `Procfile`

```text
web: gunicorn config.wsgi:application
```

---

### `runtime.txt`

```text
python-3.12.7
```

---

### `.gitignore`

```gitignore
.venv/
__pycache__/
*.pyc
db.sqlite3
media/
staticfiles/
.env
.DS_Store
```

---

## 🌐 Render Build Settings

When creating the Render Web Service, use:

```text
Build Command:
./build.sh
```

```text
Start Command:
gunicorn config.wsgi:application
```

---

## 🔐 Render Environment Variables

Add these environment variables in Render:

```env
SECRET_KEY=your-secure-secret-key
DEBUG=False
ALLOWED_HOSTS=.onrender.com
DATABASE_URL=your-render-postgres-internal-database-url
```

---

## 🗄️ Database

Local development uses SQLite by default.

Production should use PostgreSQL.

On Render:

```text
Create PostgreSQL database
Copy Internal Database URL
Add it as DATABASE_URL in the web service environment variables
```

---

## 🖼️ Image Upload Note

Locally, item images are stored in:

```text
media/store_items/
```

For production, uploaded media should eventually be moved to persistent cloud storage such as:

```text
Cloudinary
AWS S3
```

This is recommended because uploaded files on many hosting platforms may not persist permanently after redeploys.

---

## 📧 Password Reset

Teacher password reset is available from:

```text
/teacher/login/
```

Teachers can click:

```text
Forgot your password?
```

During local development, password reset emails print in the VS Code terminal.

For production, configure an email provider such as:

```text
Gmail SMTP
SendGrid
Mailgun
Amazon SES
```

---

## 🧠 Key App Logic

### Student Account Generation

When a teacher registers:

```text
Teacher enters roster count
System creates one student account per roster number
Each student gets a generated username
Each student gets a random password
```

Example:

```text
Teacher: Oliver
Roster Count: 25

Generated:
oliver01
oliver02
oliver03
...
oliver25
```

---

### Student Ticket Spending

When a student submits an order:

```text
System checks ticket balance
System checks inventory
System creates order
System creates order items
System subtracts tickets
System subtracts inventory
```

If the student does not have enough tickets, the order is blocked.

---

### Teacher Roster Management

Teachers can add or remove student accounts.

If a removed student has order history:

```text
The account is deactivated instead of permanently deleted.
```

This preserves order records.

---

### Archive Dashboard

When admin archives the dashboard:

```text
All active orders are saved into an archive batch.
The active dashboard resets.
Archived orders remain viewable later.
```

---

## ✅ Current Version

```text
PBIS Store v1.0
```

---

## ✅ Completed Features

- Django backend
- Teacher registration
- Teacher login
- Teacher password reset
- Automatic student account generation
- Anonymous roster-based student accounts
- Teacher dashboard
- Teacher ticket manager
- Teacher roster sheet
- Add/remove student accounts
- Student login
- Student store
- Live ticket total calculator
- Ticket spending limits
- Category-based item pricing
- Individual item images
- Inventory tracking
- Order creation
- Admin order dashboard
- Order filters
- Teacher-first student filter
- Order status updates
- Archive dashboard
- Archive history
- Archive detail view
- Render deployment preparation

---

## 🛠️ Future Improvements

Possible next improvements:

```text
Cloudinary image storage
Email provider setup
CSV export for archived orders
Google Sheets order sync
Airtable sync
Teacher order history page
Student order history page
Bulk ticket upload
Admin inventory low-stock alerts
Custom school branding
Role-based homepage redirects
```

---

## 👤 Project Purpose

This application was created to support a school PBIS reward system by giving staff a simple way to manage student tickets, store items, and student reward orders without using student names or student ID numbers.

The goal is to make the reward store easier to manage, easier to track, and easier for students to use.
