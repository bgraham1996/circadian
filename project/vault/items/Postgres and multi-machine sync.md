---
FileType: 🚥 Dev Item
Type: Feature
Status: Backlog
Priority: 🟢
Bucket: data
Cycle: 
DependsOn: "[[SQLite schema and repository]]"
StartDate: 
EndDate: 
tags: [data, db]
---
# Summary
Use circadia from more than one machine by pointing it at the Postgres on the LAN server, as hourglass and rosmerta do. Unscheduled until single-machine use is settled.

# Development Plan
- [ ] Put the task and score repositories behind a small `Database` protocol (as hourglass did) so a Postgres adapter can slot in.
- [ ] One consolidated baseline migration for Postgres once the SQLite schema stops moving.
- [ ] `db_url` in config; SQLite stays the default.
- [ ] A one-off `circadia migrate-to postgres` copy.

# Dependencies
##### Depends on
- [[SQLite schema and repository]]
##### Requires
- The LAN Postgres (`10.0.0.1`), `psycopg` (the `db` extra)

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
-
