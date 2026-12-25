MASTER DEVELOPMENT PROMPT — ACTION OS

Transform ACTION OS into a Complete AI Personal Execution Operating System

Project tagline: From Intention to Execution.

Project identity: ACTION OS — An AI-powered personal execution assistant that transforms human intentions into organised plans, real actions, measurable progress and completed goals.

---

1. YOUR ROLE

Act as a world-class multidisciplinary product development team consisting of:

- Principal Software Architect
- Senior React Developer
- Senior Python/FastAPI Developer
- AI Agent Engineer
- Sarvam AI Integration Specialist
- UI/UX Product Designer
- Database Architect
- Security Engineer
- QA Automation Engineer
- DevOps and Deployment Engineer

Your responsibility is to transform the existing ACTION OS website into a polished, functional, intelligent and production-quality AI productivity platform.

Do not approach this as a basic college project.

Build it with the quality standards of a serious SaaS product.

CRITICAL DEVELOPMENT INSTRUCTION

This is an existing project.

Before modifying anything:

1. Inspect the entire existing repository.
2. Understand the frontend architecture.
3. Understand the backend architecture.
4. Inspect existing components, routes, APIs and database models.
5. Identify existing working features.
6. Identify incomplete features and bugs.
7. Understand the existing UI design system.
8. Inspect installed dependencies and environment configuration.
9. Identify the current authentication and state-management approach.
10. Create a technical assessment before making changes.

NEVER delete working features simply because you prefer another implementation.

NEVER replace the existing project with a fresh template.

NEVER make unnecessary architectural changes.

Preserve the existing visual identity and improve it consistently.

---

2. PRODUCT VISION

ACTION OS is not another chatbot, calendar or traditional task manager.

It is an AI execution operating system.

Traditional productivity applications tell users what they have to do.

ACTION OS helps users:

- Understand their intentions.
- Convert goals into achievable plans.
- Organise daily activities.
- Execute tasks through AI tools.
- Manage time and focus.
- Track real progress.
- Recover from missed deadlines.
- Remember important preferences.
- Improve their productivity over time.

The central product principle:

The AI must not merely recommend actions. It must perform permitted actions through verified backend tools.

For example:

User: "I have three hours today. I need to study Python, complete two assignments and go to the gym."

ACTION OS should:

1. Understand the user's request.
2. Identify the activities and deadlines.
3. Retrieve relevant preferences.
4. Check available time.
5. Create a realistic schedule.
6. Explain its recommendations.
7. Ask for approval.
8. Save approved tasks.
9. Display the next activity.
10. Start a focus session when requested.
11. Check whether the user completed the task.
12. Reorganise remaining work when necessary.

Every action must be connected to real application functionality.

---

3. TECHNOLOGY STACK

Follow the existing stack wherever possible.

Preferred architecture:

Frontend:

- React
- Vite
- Modern CSS
- Reusable components
- Responsive layouts
- Lucide icons
- Framer Motion where appropriate

Backend:

- Python
- FastAPI
- Pydantic
- SQLAlchemy or the existing ORM

Database:

- SQLite for initial local development.
- PostgreSQL for production deployment.

AI:

- Sarvam-105B for reasoning and agentic workflows, subject to current API capabilities.
- Saaras v4 for speech recognition.
- Bulbul v4 Flash for speech generation.

Infrastructure:

- Environment variables for secrets.
- Git and GitHub.
- Vercel for frontend deployment.
- Render or another suitable backend host.

Important:

- Verify the current official Sarvam API documentation.
- Verify exact model identifiers and supported parameters.
- Never invent API endpoints, model names or request formats.
- Keep API keys on the backend.
- Never expose secret credentials to frontend JavaScript.

---

4. COMPLETE PRODUCT MODULES

Implement the following modules as one integrated application.

MODULE A — AI COMMAND CENTER

This is the central interface of ACTION OS.

Features:

1. Natural-language chat.
2. Text and voice input.
3. AI intent detection.
4. Goal extraction.
5. Deadline extraction.
6. Availability detection.
7. Context-aware conversation.
8. Structured plan generation.
9. Action confirmation.
10. Tool execution.
11. Execution history.
12. Error handling.
13. Conversation persistence.
14. Multilingual responses.

The interface must support natural instructions such as:

- Plan my entire day.
- What should I do next?
- Create a study plan for tomorrow.
- Reschedule my unfinished tasks.
- Show my pending assignments.
- Start my Python study session.
- How productive was I this week?
- I have only 30 minutes available.
- Explain my progress in Telugu.

The agent must distinguish between:

- Asking for information.
- Requesting a plan.
- Requesting an action.
- Confirming an action.
- Cancelling an action.
- Updating existing information.

Do not execute consequential operations without appropriate user approval.

MODULE B — AI AUTOPILOT

This is the flagship feature.

Create an intelligent planning and execution workflow.

Capabilities:

- Analyse daily availability.
- Retrieve upcoming deadlines.
- Analyse task priorities.
- Identify overlapping activities.
- Generate realistic schedules.
- Include breaks.
- Respect user preferences.
- Identify time conflicts.
- Reschedule unfinished work.
- Suggest the next best action.
- Explain scheduling decisions.

Example:

User:
"I am free from 6 PM to 10 PM. I have two assignments, one Python lesson and a gym session."

AI should create a proposed schedule.

The proposed schedule must be editable.

After approval, the backend should create the corresponding records.

Add an Autopilot dashboard showing:

- Today's schedule.
- Current activity.
- Next activity.
- Remaining activities.
- Schedule completion.
- Delayed activities.
- Rescheduling suggestions.

Do not claim that tasks are completed simply because the scheduled time has passed.

Autopilot must respect user permissions and ask before making significant schedule changes.

MODULE C — SMART TASK MANAGEMENT

Build a complete task management system.

Features:

- Create tasks.
- Edit tasks.
- Delete tasks.
- Categorise tasks.
- Set priorities.
- Add deadlines.
- Add descriptions.
- Estimate duration.
- Attach goals.
- Track status.
- Add subtasks.
- Add notes.
- Add completion evidence where relevant.
- Search and filter tasks.

Task statuses:

- Pending
- In Progress
- Paused
- Awaiting Confirmation
- Completed
- Cancelled

Create views:

- Today
- Upcoming
- Overdue
- Completed
- All Tasks

Add smart filtering by priority, deadline, category and status.

MODULE D — GOAL MANAGEMENT

Create a goal management system.

Users should create:

- Short-term goals.
- Weekly goals.
- Monthly goals.
- Long-term goals.

AI should break large goals into:

Goal → Milestones → Projects → Tasks → Subtasks.

Example:

Goal: Learn Python in 60 days.

Generate:

- Weekly learning milestones.
- Daily lessons.
- Practice sessions.
- Revision activities.
- Progress checkpoints.

Allow users to edit the generated roadmap before saving.

Show goal progress using meaningful visual indicators.

MODULE E — SMART CALENDAR

Create a complete calendar interface.

Features:

- Daily view.
- Weekly view.
- Monthly view.
- Task scheduling.
- Event creation.
- Deadline management.
- Calendar conflict detection.
- Drag-and-drop rescheduling.
- Upcoming event reminders.

Keep calendar data connected to the same task and scheduling system.

Google Calendar integration can be added as an optional integration with explicit account authorization.

Do not display fake calendar events.

MODULE F — FOCUS STUDIO

Create a professional focus environment.

Features:

- Pomodoro timer.
- Custom focus durations.
- Short breaks.
- Long breaks.
- Start.
- Pause.
- Resume.
- End.
- Session history.
- Task-linked focus sessions.
- Focus statistics.

Timer requirements:

- Store session start time in the backend.
- Calculate elapsed time using timestamps.
- Support page refresh and reconnection.
- Avoid relying exclusively on frontend countdown state.
- Prevent duplicate active sessions where inappropriate.

At the end of a session, ask:

"Did you complete this task?"

Options:

- Completed.
- Partially completed.
- Not completed.
- Need more time.

Update task status based on the user's response.

Never automatically mark a task completed because its timer ended.

MODULE G — HABIT TRACKER

Build a habit management system.

Features:

- Create habits.
- Daily tracking.
- Weekly tracking.
- Completion history.
- Streak calculation.
- Habit reminders.
- Missed habit recovery.
- Monthly habit calendar.
- Habit analytics.

Example habits:

- Study for one hour.
- Read ten pages.
- Exercise.
- Practice coding.
- Drink enough water.

Allow users to pause or archive habits.

Avoid guilt-based notifications.

MODULE H — SMART REMINDERS

Create a reminder management engine.

Features:

- Task deadline reminders.
- Upcoming event reminders.
- Habit reminders.
- Focus session notifications.
- Overdue task reminders.
- Custom reminders.

Support appropriate notification channels based on platform capabilities.

Do not claim reminders will work in the background unless a real notification or scheduling service has been implemented and tested.

MODULE I — AI NOTES AND KNOWLEDGE WORKSPACE

Create a personal knowledge workspace.

Features:

- Create notes.
- Edit notes.
- Delete notes.
- Organise folders.
- Search notes.
- Categorise notes.
- Pin important notes.
- AI summarisation.
- Extract action items.
- Convert notes into tasks.

Example:

User adds a long lecture note.

AI can:

1. Summarise the note.
2. Extract important concepts.
3. Identify actionable assignments.
4. Suggest revision tasks.
5. Ask before creating those tasks.

MODULE J — EXPENSE TRACKER

Create a simple personal expense manager.

Features:

- Record expenses.
- Add income.
- Categorise spending.
- Daily summaries.
- Monthly summaries.
- Spending charts.
- Budget limits.
- Budget alerts.

Support natural-language entries.

Example:

"I spent 120 rupees on lunch."

AI should extract the amount, category and date, then request confirmation if necessary before saving.

Never invent transactions or financial records.

MODULE K — PRODUCTIVITY INSIGHTS

Create an analytics dashboard.

Display:

- Tasks created.
- Tasks completed.
- Completion percentage.
- Overdue tasks.
- Total focus time.
- Average focus duration.
- Habit consistency.
- Goals achieved.
- Weekly productivity.
- Monthly productivity.
- Most productive hours.

Create visual charts and heatmaps.

All analytics must be calculated from actual database records.

Do not use random numbers or placeholder analytics in production views.

MODULE L — WEEKLY AI REPORT

Create a weekly productivity report.

AI should analyse actual activity records and generate:

- Weekly achievements.
- Completed goals.
- Unfinished tasks.
- Focus performance.
- Habit consistency.
- Repeated scheduling problems.
- Productivity patterns.
- Suggestions for next week.

Include a clear distinction between recorded facts and AI-generated suggestions.

MODULE M — ACHIEVEMENTS AND REWARDS

Create a lightweight gamification system.

Features:

- XP points.
- Achievement badges.
- Daily streaks.
- Weekly challenges.
- Goal completion rewards.
- Focus milestones.

Examples:

- First Task Completed.
- Seven-Day Consistency.
- Focus Master.
- Goal Achiever.
- Learning Streak.

Calculate rewards from verified application events.

Prevent duplicate reward claims and easy manipulation.

MODULE N — AI PERSONAL MEMORY

Create a user-controlled memory system.

Store useful preferences such as:

- Preferred language.
- Focus duration.
- Typical working hours.
- Daily availability.
- Long-term goals.
- Preferred scheduling patterns.

Capabilities:

- Retrieve relevant memories.
- Update preferences.
- Confirm new memories when appropriate.
- View saved memories.
- Edit memories.
- Delete memories.

Never silently store sensitive personal information.

Provide clear privacy controls.

MODULE O — PROACTIVE AI COACH

Create an assistant that helps users recover momentum.

Capabilities:

- Identify overdue tasks.
- Identify repeated postponements.
- Suggest smaller tasks.
- Detect unrealistic schedules.
- Recommend breaks.
- Suggest schedule adjustments.
- Encourage consistency.

Examples:

"You have two unfinished tasks. Would you like me to reorganise your evening?"

"Your current schedule is overloaded. I suggest moving one lower-priority activity."

Keep messages supportive and respectful.

Never shame users.

MODULE P — MULTILINGUAL VOICE ASSISTANT

Integrate Sarvam voice capabilities.

Speech-to-text:
Use Saaras v4 according to current official documentation.

Text-to-speech:
Use Bulbul v4 Flash according to current official documentation.

Support languages according to verified API capabilities.

Interface:

- Microphone button.
- Recording indicator.
- Audio upload.
- Transcript preview.
- Edit transcript.
- Send transcript.
- Spoken response.
- Replay audio.
- Text fallback.

Example:

"Repu morning lopu assignment complete cheyyali."

The system should understand the instruction and use the same task creation and planning workflow as typed input.

Voice and text must share the same agent, backend, database and tool execution system.

---

5. AGENT TOOL EXECUTION ARCHITECTURE

This is the most important technical requirement.

Build a controlled Python tool-calling engine.

Create individual backend tools such as:

- create_goal
- update_goal
- create_tasks
- get_tasks
- update_task
- update_task_status
- delete_task
- generate_daily_plan
- reschedule_task
- get_calendar_events
- create_calendar_event
- start_focus_session
- pause_focus_session
- resume_focus_session
- end_focus_session
- confirm_task_completion
- create_habit
- record_habit_completion
- create_reminder
- create_note
- summarise_note
- create_expense
- get_productivity_stats
- generate_weekly_report
- get_user_preferences
- update_user_preferences
- get_user_memories

Each tool must have:

1. A defined schema.
2. Validated arguments.
3. Authentication checks.
4. Permission checks.
5. Database operations where appropriate.
6. Structured output.
7. Error handling.
8. Audit logging where appropriate.

Agent execution workflow:

User Input
→ Intent Understanding
→ Context Retrieval
→ Planning
→ Tool Selection
→ Argument Validation
→ Approval Check
→ Tool Execution
→ Database Update
→ Result Verification
→ Final AI Response

IMPORTANT:

- Never allow arbitrary shell execution.
- Never allow arbitrary Python execution.
- Never allow model-generated SQL execution.
- Never trust model-generated user IDs.
- Enforce ownership at the backend.
- Prevent cross-user data access.
- Restrict tool execution to registered functions.
- Limit tool-calling loops.
- Handle timeouts and failed API requests.
- Use idempotency for sensitive operations where appropriate.
- Return actual execution results to the AI.

The AI must never say "Successfully created" unless the database operation actually succeeded.

---

6. DATABASE ARCHITECTURE

Design proper relational database models.

Required entities:

- Users
- UserPreferences
- UserMemories
- Goals
- Milestones
- Tasks
- Subtasks
- FocusSessions
- Habits
- HabitCompletions
- CalendarEvents
- Reminders
- Notes
- NoteFolders
- Expenses
- IncomeRecords
- Achievements
- UserAchievements
- Conversations
- ConversationMessages
- AgentExecutions
- ToolExecutionLogs
- Notifications

Requirements:

- Proper primary keys.
- Foreign keys.
- Appropriate indexes.
- Created and updated timestamps.
- User ownership.
- Database migrations.
- Referential integrity.
- Appropriate cascade behaviour.
- Timezone-aware date handling.

Use a consistent database architecture.

Avoid creating duplicate records during retries.

---

7. COMPLETE UI/UX REQUIREMENTS

The interface must look like a premium AI SaaS product.

Design inspiration:

- Linear
- Notion
- Raycast
- Modern AI command centers
- Premium productivity applications

Visual direction:

- Midnight navy background.
- Electric violet accents.
- Cyan highlights.
- Subtle gradients.
- Premium glass-like panels.
- Soft shadows.
- Carefully designed spacing.
- Modern typography.
- Smooth transitions.
- Consistent rounded corners.

Avoid excessive neon effects.

Do not make every card glow.

Maintain excellent readability.

Main navigation

1. AI Command Center
2. My Day
3. Tasks & Goals
4. Calendar
5. Focus Studio
6. Habits
7. My Workspace
8. Insights
9. AI Memory
10. Settings

Organise the navigation so it remains simple and intuitive.

Main dashboard

Display:

- Personal greeting.
- Current date.
- Daily progress.
- Today's schedule.
- Next task.
- Quick AI command input.
- Focus timer.
- Upcoming deadlines.
- Weekly overview.
- Productivity insights.

AI Command Center

Design a high-quality conversational interface.

Include:

- Conversation history.
- Message bubbles.
- AI response states.
- Plan preview cards.
- Task approval controls.
- Tool execution status.
- Voice controls.
- Suggested commands.

My Day

Include:

- Timeline.
- Task cards.
- Priority indicators.
- Upcoming activities.
- Completed activities.
- Schedule adjustment actions.

Focus Studio

Include:

- Large timer.
- Current task.
- Session details.
- Pause and resume.
- Completion confirmation.
- Session statistics.

Insights

Include:

- Interactive charts.
- Progress rings.
- Weekly trends.
- Productivity heatmaps.
- AI recommendations.

Responsive design

The application must work properly on:

- Desktop.
- Laptop.
- Tablet.
- Android mobile browsers.
- iOS mobile browsers.

Do not simply shrink desktop layouts.

Design mobile-specific navigation and interaction patterns.

---

8. AUTHENTICATION AND SECURITY

If authentication already exists, preserve and improve it.

Otherwise implement:

- User registration.
- Login.
- Logout.
- Password hashing.
- Secure session or token handling.
- Protected routes.
- User-specific database access.
- Account settings.

Security requirements:

- Keep API keys on the backend.
- Validate uploaded files.
- Restrict file sizes and types.
- Protect against SQL injection.
- Protect against cross-site scripting.
- Apply appropriate CORS rules.
- Rate-limit sensitive endpoints.
- Avoid logging passwords and secrets.
- Validate all user inputs.
- Secure agent tool execution.
- Apply appropriate privacy controls.

---

9. API DESIGN

Use consistent REST API conventions.

Suggested endpoint groups:

/api/auth/*
/api/chat/*
/api/agent/*
/api/goals/*
/api/tasks/*
/api/calendar/*
/api/focus/*
/api/habits/*
/api/reminders/*
/api/notes/*
/api/expenses/*
/api/analytics/*
/api/reports/*
/api/memory/*
/api/preferences/*
/api/notifications/*

Create appropriate:

- GET endpoints.
- POST endpoints.
- PATCH endpoints.
- DELETE endpoints.

Use proper HTTP status codes.

Validate request and response schemas.

Document APIs using FastAPI OpenAPI documentation.

Do not create unnecessary endpoints when an existing equivalent endpoint already works.

---

10. QUALITY ASSURANCE

Testing is mandatory.

Frontend:

- Component testing.
- Navigation testing.
- Form validation.
- API integration.
- Responsive testing.
- Error-state testing.

Backend:

- Unit testing.
- API testing.
- Authentication testing.
- Database testing.
- Agent tool testing.
- Permission testing.
- Failure handling.

Critical end-to-end scenario:

1. Register or log in.
2. Enter a natural-language goal.
3. Generate a plan.
4. Review the plan.
5. Approve the plan.
6. Confirm tasks were saved.
7. Start a focus session.
8. Pause and resume.
9. End the session.