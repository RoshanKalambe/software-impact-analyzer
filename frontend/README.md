# Software Impact Analyzer

An AI-powered software change impact analysis system that helps developers understand code changes, identify affected components, visualize dependencies, and assess potential risks before making changes to a software project.

## Overview

Software Impact Analyzer is a full-stack application designed to analyze different versions of software projects.

Users can upload a project as a ZIP file, maintain multiple versions, compare code changes, and analyze their potential impact using static code analysis and dependency relationships.

The system provides an interface for understanding how changes in one part of a codebase may affect other components.

## Key Features

- **Project Management:** Upload and manage software projects using ZIP files.
- **Version Management:** Maintain multiple versions of uploaded projects.
- **File Comparison:** Identify added, modified, deleted, and unchanged files.
- **AST-Based Analysis:** Detect changes in classes, functions, and methods.
- **Code Diff Viewer:** Inspect code differences between project versions.
- **Impact Analysis:** Evaluate potential change impact using risk scores and severity levels.
- **Dependency Graph:** Visualize relationships and dependencies between code components.
- **Analysis History:** Access previously performed analyses.
- **Dashboard:** View project statistics and analysis activity.

## Technology Stack

### Frontend
- React
- JavaScript
- Vite
- React Router
- Axios
- Monaco Editor
- XYFlow
- Lucide React

### Backend
- Python
- FastAPI
- SQLAlchemy
- Python AST

### Database
- MySQL

### Development Tools
- Git
- GitHub
- VS Code
- Postman

## Project Structure

```text
software-impact-analyzer/
│
├── backend/
│   ├── app/
│   │   ├── analyzer/
│   │   ├── ml/
│   │   ├── models/
│   │   ├── routes/
│   │   ├── services/
│   │   ├── utils/
│   │   ├── database.py
│   │   └── main.py
│   │
│   ├── upload/
│   ├── uploads/
│   ├── .env.example
│   └── requirements.txt
│
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── api/
│   │   ├── assets/
│   │   ├── components/
│   │   └── pages/
│   ├── .env.example
│   ├── package.json
│   └── vite.config.js
│
├── documentation/
├── sample_project/
├── .gitignore
└── README.md
```

## Getting Started

### Prerequisites

Make sure you have installed:

- Python
- Node.js and npm
- MySQL Server
- Git

### 1. Clone the Repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
```

```bash
cd software-impact-analyzer
```

### 2. Backend Setup

Navigate to the backend directory:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```bash
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Create a `.env` file inside the `backend` directory using `.env.example` as a reference.

Configure your MySQL database credentials:

```env
DB_HOST=localhost
DB_PORT=3306
DB_NAME=software_impact_analyzer
DB_USER=your_mysql_username
DB_PASSWORD=your_mysql_password
```

Create the MySQL database before starting the backend.

### 4. Start the Backend

From the backend directory, run:

```bash
uvicorn app.main:app --reload
```

Backend:

```text
http://127.0.0.1:8000
```

API Documentation:

```text
http://127.0.0.1:8000/docs
```

### 5. Frontend Setup

Open another terminal and navigate to the frontend directory:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Create a `.env` file using the frontend `.env.example`:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Start the frontend:

```bash
npm run dev
```

Open the local URL displayed in your terminal.

## Application Workflow

1. Upload a software project as a ZIP file.
2. Upload additional versions of the project.
3. Select two versions for comparison.
4. Review file-level and AST-level changes.
5. Explore code differences.
6. Perform impact analysis.
7. Visualize component dependencies.
8. Review previous analysis records.

## Screenshots

Application screenshots will be added here.

## Future Improvements

- User authentication and authorization.
- Support for additional programming languages.
- Improved machine-learning-based impact prediction.
- Cloud deployment.
- Enhanced reporting capabilities.

## License

This project is currently available for educational and development purposes. A formal license can be added before public distribution.