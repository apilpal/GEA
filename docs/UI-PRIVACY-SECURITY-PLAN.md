GEA Modern School UI — Detailed Specifications

Scope: Students Management + Dashboard
Design direction: Modern School
Device priority: Mobile and Desktop
Data policy: Real database data only
Implementation status: Planning only — no code changes

---

1. Shared Design System

1.1 Visual direction

- Clean, modern school-management interface.
- Professional and uncluttered layout.
- Consistent typography, spacing, icons and colors.
- Light and dark theme compatibility.
- Clear visual hierarchy.
- Accessible contrast and readable text.

1.2 Responsive layout

- Mobile: 360px–767px.
- Tablet: 768px–1023px.
- Desktop: 1024px and above.

Desktop:

- Sidebar navigation.
- Header with page title, notifications and profile.
- Main content area with responsive grid.

Mobile:

- Compact header.
- Collapsible navigation or bottom navigation where appropriate.
- Full-width content.
- Cards instead of wide data tables.
- Touch-friendly controls.

1.3 Shared components

- AppHeader
- AppSidebar
- MobileNavigation
- PageHeader
- Breadcrumbs
- SummaryCard
- SearchInput
- FilterPanel
- DataTable
- StudentCard
- StatusBadge
- EmptyState
- LoadingState
- ErrorState
- ConfirmDialog
- Pagination
- NotificationPanel

All shared components must use consistent design tokens.

---

2. Students Management

2.1 Students listing page

Desktop layout

1. Page title: Students.
2. Add Student action, subject to permission.
3. Search input.
4. Filters:
   - Class
   - Section
   - Admission status
   - Transport route, where applicable
5. Total student count from the database.
6. Student data table.
7. Pagination controls.

Table columns

- Admission Number
- Student Name
- Class
- Section
- Guardian
- Contact, subject to permission
- Status
- Actions

Table behavior

- Sortable columns where supported.
- Stable ordering between pages.
- Server-side pagination.
- Search and filters must work together.
- Preserve filters when navigating between pages.
- Show the actual total matching records.

2.2 Mobile student listing

Replace the desktop table with student cards.

Each card:

- Student name.
- Admission number.
- Class and section.
- Status.
- Guardian name, subject to permission.
- View Profile action.

Search and filters should remain accessible without occupying excessive screen space.

2.3 Student profile

Profile sections:

1. Overview
   
   - Student identity and admission details.
   - Class and section.
   - Current status.

2. Guardian
   
   - Guardian details.
   - Contact information according to permissions.

3. Attendance
   
   - Attendance summary.
   - Attendance history.
   - Appropriate empty state.

4. Academic
   
   - Examination records.
   - Marks and academic history.

5. Fees
   
   - Fee summary and payment records.
   - Only authorized roles can access financial details.

2.4 Add/Edit Student

Use a clear form with grouped fields:

- Personal information.
- Admission information.
- Class and section assignment.
- Guardian information.
- Optional transport information.

Requirements:

- Field validation.
- Clear required-field indicators.
- Helpful validation messages.
- Prevent accidental duplicate submissions.
- Confirmation before destructive actions.
- Permission checks on the backend.

2.5 Student API requirements

Existing GET /students/ supports skip and limit, with a default limit of 100 and maximum of 1000.

The UI should use server-side pagination rather than loading every student.

The API specification should include:

- Search query.
- Class and section filters.
- Status filter.
- Transport route filter, if supported by the data model.
- Page size and offset.
- Total matching record count.
- Stable sorting.
- Role-based data scope.

Search results must not bypass student permissions.

---

3. Dashboard

3.1 Dashboard layout

Header

- Welcome message.
- Current school context.
- Notification access.
- User profile menu.

Main sections

1. Role-specific summary cards.
2. Attendance overview.
3. Recent school activity.
4. Useful quick actions.
5. Charts and reports available to the current role.

3.2 Admin dashboard

Summary:

- Total students.
- Total teachers.
- Attendance overview.
- School operational summary.
- Authorized financial summary, if required.

Additional sections:

- Student enrollment trends.
- Attendance trends.
- Recent real school activity.
- Quick actions.

3.3 Teacher dashboard

Summary:

- Assigned classes.
- Students in assigned classes.
- Attendance pending.
- Marks or assessment tasks.

Additional sections:

- Today's classes.
- Attendance actions.
- Recent class activity.
- Academic tasks.

Teacher dashboard must not expose restricted fee information.

3.4 Office Clerk dashboard

Summary:

- Authorized fee collection totals.
- Pending fee records.
- Relevant student administration tasks.

Additional sections:

- Recent fee transactions.
- Student administration shortcuts.
- Pending office tasks.

3.5 Accountant dashboard

Summary:

- Authorized collection totals.
- Pending payments.
- Financial reporting information.

Additional sections:

- Collection trends.
- Recent financial activity.
- Authorized financial reports.

3.6 Dashboard data rules

- All summary cards must use real database values.
- An empty database must show zero or an appropriate empty state.
- Remove hardcoded Recent Activity.
- Remove demo-number fallback behavior.
- Never invent attendance or fee values.
- Do not use the finance-restricted reports endpoint as the teacher dashboard data source.
- Dashboard APIs must enforce role permissions on the backend.

---

4. Loading, Empty and Error States

Every page must support four states:

Loading

Show skeletons or loading indicators.

Empty

Show a helpful message when there are no records.

Error

Show a clear error message without exposing internal server details.

Retry

Provide a retry action when a request fails.

A failed student profile tab should not prevent unrelated profile sections from loading.

---

5. Accessibility and Usability

- Keyboard-accessible controls.
- Clear focus indicators.
- Accessible labels for form fields.
- Readable text at mobile sizes.
- Sufficient color contrast.
- Status must not rely on color alone.
- Touch-friendly interactive controls.
- Useful confirmation messages after successful actions.

---

6. Security and Privacy Requirements

- Backend authorization is mandatory.
- UI hiding alone is not security.
- Teachers must not access restricted financial information.
- Student data must follow role-based access rules.
- Avoid unnecessary exposure of guardian contact details.
- Do not place sensitive information in browser storage unnecessarily.
- Follow the existing security issues SEC-1 through SEC-9.
- Privacy and DPDP readiness must be reviewed separately; UI implementation alone does not establish compliance.

---

7. Acceptance Criteria

Students

- [ ] Desktop table works.
- [ ] Mobile cards work.
- [ ] Search works with filters.
- [ ] Server-side pagination works.
- [ ] Total count matches database results.
- [ ] Student profile sections load independently.
- [ ] Add/Edit forms validate correctly.
- [ ] Unauthorized data is not exposed.
- [ ] Existing records remain unchanged.

Dashboard

- [ ] Dashboard changes according to user role.
- [ ] All displayed numbers come from authorized database queries.
- [ ] Empty database displays actual zero/empty states.
- [ ] Fake Recent Activity is removed.
- [ ] Teacher dashboard works without finance-only access.
- [ ] Quick actions perform their intended actions.
- [ ] Charts use real data.
- [ ] Errors and retry states work.

Responsive testing

- [ ] 360px mobile.
- [ ] 390px mobile.
- [ ] 768px tablet.
- [ ] 1024px desktop.
- [ ] 1440px desktop.
- [ ] Light and dark themes.
- [ ] Keyboard navigation.

---

8. Recommended Implementation Order

1. UX-6 — Shared design foundation.
2. UX-4 — Loading, empty, error and retry states.
3. STU-1 — Student API pagination, search and filters.
4. STU-2 — Desktop table and mobile cards.
5. STU-3 — Student profile and independent sections.
6. DSH-5 — Role-scoped dashboard data API (new proposed task).
7. DSH-1 — Dashboard UI.
8. DSH-2 — Real activity and removal of demo data.
9. DSH-3 — Attendance and school-calendar rules.
10. Regression testing.

Important: Existing GitHub issues should be updated where their scope already covers these requirements. DSH-5 is proposed as a new task under Dashboard Epic #76.

No source code, database records, or GitHub issues have been changed as part of this specification.y

