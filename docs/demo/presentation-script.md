# OpenGym · Seven-minute presentation script

Use the [rehearsal setup](rehearsal.md) before starting. Poetence (Seat 5) hosts the presentation. Read the spoken lines in order. *Italics are actions.* The last section is for questions after the demo.

Show the [journey diagram](OpenGym-demo-visuals.pdf) on page 1. Use the live dashboard for revenue because page 2 predates the rehearsal history. The [December 14 rehearsal CSV](revenue.csv) comes from [this read-only query](revenue.sql). It counts new agreements by start month. The schema has no order or payment ledger.

## From the map to the gym · 0:00–2:30

### 0:00–0:35 · Poetence · Host (Seat 5)

*Show the team slide, then switch to the user journey diagram.*

I’m Poetence. I’ll introduce OpenGym. Thierno will show discovery, Deb will explain our database, Daniel and Tamim will play a resident and a city employee, and Ayub will cover revenue.

Imagine crossing Queens for a workout and finding a broken pull-up bar. We built OpenGym with React, FastAPI and PostgreSQL so residents can find free equipment and cities can respond to problems. Subscriptions and advertising fund the service.

### 0:35–1:00 · Thierno · Two user journeys

*Show the two paths on the journey diagram. Trace each row once.*

Today we’re following Maya in Queens. First, she finds a gym and posts a review that helps Evan plan his workout. Then she reports a loose grip. Sam, a city employee, resolves it, and Maya sees the result. Deb, how do we connect those records?

### 1:00–1:40 · Deb · The data model

*On the ERD, point to gyms, gym_equipment and equipment_types.*

Our database has 11 tables. The subscription and advertising tables on the left support our business model. Now look at gyms and equipment types. One gym can have several types, and one type can appear at many gyms.

We connect them through gym_equipment. Its primary key combines the gym ID and equipment type ID. To answer ‘How many pull-up bars are at Hunter’s Point?’ we need both IDs. Quantity and condition depend on that whole key. That’s how this table meets second normal form. Thierno, let’s see the actual inventory.

### 1:40–2:30 · Thierno · Gym discovery

*As Maya, search Long Island City. Select Hunter’s Point, scroll to Equipment and Accessibility, then open Reviews.*

Here’s Maya’s search. I’ll type Long Island City and select Hunter’s Point South Park. The map shows where it is, and the list gives us the exact same gym.

Before Maya makes the trip, she can see two pull-up bars, one set of parallel bars, and a sit-up bench. There’s also a paved route to the fitness area. We’re reading that inventory directly from PostgreSQL. Daniel, what can Maya share after her workout?

## Follow one report · 2:30–5:00

### 2:30–3:05 · Daniel · Post a review

*As Maya, choose 5 stars. Type “Great river view and plenty of room.” Click Post review. Switch to Evan’s open Reviews tab.*

Maya liked the workout, so I’ll give the gym five stars and leave a quick comment. Watch what happens to the review count and average rating.

Now we’re signed in as Evan, a different resident. Here’s Maya’s comment on his screen. I haven’t refreshed the page. Both tabs read from the same database, and the reviews update every few seconds.

### 3:05–3:55 · Daniel · Report a problem

*Return to Maya. Click Report a problem → Pull-up bars. Type “The right grip is loose on the taller bar.” Click Send report → Track your reports.*

A review helps the next visitor, but this loose grip needs someone to fix it. Maya can choose from the equipment listed at this gym. I’ll select the pull-up bars and describe exactly where the problem is.

When I click Send report, the app calls submit_maintenance_request. It creates one row and returns its ID. The database also checks that the author is a resident. Here’s the new ID under My reports, and the status is Open.

Remember this number. Tamim, can you find the same report on the staff side?

### 3:55–5:00 · Tamim · Resolve the same report

*Say the new ID aloud. In Sam’s Queue, match that ID and the loose-grip description. Leave the original parallel-bar report open.*

Sam works for New York City Parks. His queue includes Hunter’s Point, but the report at our second gym in Troy belongs to a different municipality. The server uses Sam’s account to decide which requests he can manage.

Here’s the same report Daniel just sent. Let’s assume the crew has replaced the loose grip.

*Click Mark resolved → Confirm. Switch back to Maya’s My reports. Pause for the status and resolution time.*

That click runs resolve_maintenance_request. It checks that the request is open and belongs to Sam’s municipality, then saves the status and resolution time together. Back in Maya’s account, we can see exactly when it was resolved. Ayub, how does that change the city’s report?

## Show the result · 5:00–7:00

### 5:00–5:30 · Ayub · Maintenance reporting

*Return to Sam. Open Reports & revenue. Point to Maintenance requests by gym. Click Export for Excel.*

Here’s the result of that repair. Hunter’s Point has one request still open and one resolved. The open one is the original parallel-bar issue. The resolved one is the loose grip we just followed.

I’ll click Export for Excel. That generates a maintenance CSV using the same query as the table. Now let’s look at how OpenGym earns money.

### 5:30–6:10 · Ayub · Revenue and new agreements

*Open Reports & revenue with All services and Last 12 months. Show the active contracts, then switch to Orders by month and select Advertising.*

Residents use OpenGym for free. The city’s $900 annual plan works out to $75 a month. The platform also earns $125 a month from Hudson Cycle & Repair. Together that’s $200 in monthly contract value.

Over 12 months, our rehearsal data shows $3,100 in estimated revenue across 25 new agreements. Filtering to advertising shows 24 campaigns worth $2,200 over that period. Each agreement counts once when it starts, even if it runs for several months. We don’t track payments.

### 6:10–6:40 · Poetence · Teamwork and extra credit

*Show the merged GitHub PRs or a screenshot. Point to the team’s list of extra-credit candidates.*

We agreed on the database fields and API responses first, so we could build features in parallel. Here are the reviews, staff queue and reporting changes we merged through GitHub.

For extra-credit consideration, we’d like to show the interactive map, the Excel-compatible export alongside the live dashboard, and the safeguards that prevent two staff members from resolving the same report twice.

### 6:40–7:00 · Poetence · Takeaway and close

*Leave the live app visible. Save the database inspection for questions.*

Our biggest lesson came from the equipment list. A gym and a bench can both exist without that bench being at that gym. A composite foreign key lets PostgreSQL enforce that distinction. We’re ready to trace a new report together.

## Instructor verification · After the demo

### SETUP · Before anyone speaks

*Use one laptop and three tabs. Poetence hosts. Italic lines are stage directions.*

Run bash rehearse.sh. Open Maya on Explore, Evan on Hunter’s Point Reviews and Sam on Queue. Prepare the team slide, both demo visuals, final ERD, SQL files and merged PRs. Run the inspection command printed at startup in a second terminal.

### DEB · Why can’t I report a bench in Troy?

*Point to maintenance_requests_equipment_fk in 001_schema.sql.*

The report must match an existing pair of gym ID and equipment type ID in gym_equipment. Troy has no sit-up bench in our demo, so PostgreSQL rejects that combination even if someone bypasses the form.

### DANIEL · Where are your triggers?

*Open 003_resident_submissions.sql. Show both CREATE TRIGGER statements.*

The review and request tables each have a trigger. Both call require_resident_author before an insert or a change of author. If the author is a staff account, PostgreSQL rejects the write.

### TAMIM · What if two staff members click Resolve?

*Show api/staff/routes.py and 002_resolve_maintenance_request.sql.*

We lock the request row during the transaction. The first resolution commits. The second waits, then sees that it’s already resolved and gets a conflict. An out-of-city request stays hidden.

### DEB · Can you prove rollback works?

*Show the last transaction in api/tests/test_rehearsal.py.*

Our test calls submit_maintenance_request and resolve_maintenance_request in one transaction, forces a rollback, then checks that the new row is gone. We can rerun the tests with bash rehearse.sh --test on a separate database.

### POETENCE · How do the changes reach another screen?

*Keep the same gym open in two tabs. Let the instructor choose a new comment.*

React checks the FastAPI endpoints about every three seconds. Once a write commits in PostgreSQL, the next successful request shows it in the other tab.

### AYUB · Why does an annual plan show $75?

*Show the subscription, active ad and monthly breakdown.*

We divide the annual price by twelve and count the platform ad once. The monthly counts in revenue.sql use each contract’s start date. These represent new agreements, not paid orders.
