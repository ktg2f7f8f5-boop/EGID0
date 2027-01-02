# Stage log

One file for each stage. A stage's own final commit cannot name itself, so its merge commit and the checks on it are written in the next stage's change.

States, never mixed: IMPLEMENTED, TESTED, VERIFIED, ACCEPTED_BY_OWNER, DEFERRED, BLOCKED, NOT_STARTED.
Raw results and backups are not in this public repository. Stages 09 to 19 name their files with their SHA-256. For stages 01 to 07 and 20 to 24 there is [one page of fingerprints](EVIDENCE-SHA256.md).

| Stage | Subject | State |
|---|---|---|
| [01](STAGE-01.md) | Ended sessions, master data, supplier payments, queued work, API keys | TESTED |
| [02](STAGE-02.md) | A key taken back while its request runs, rights and proof of the security logs | TESTED |
| [03](STAGE-03.md) | A payment to a supplier with three people, booked by the server | TESTED |
| [04](STAGE-04.md) | Live connections while the web server or Redis is really down | TESTED |
| [05](STAGE-05.md) | Restore in a second environment with the key carried apart | TESTED here, DEFERRED on an independent server |
| [06](STAGE-06.md) | Our own bank accounts with three people, and no money on an unapproved one | TESTED |
| [07](STAGE-07.md) | Attack on the way money leaves | TESTED, not reviewed by anyone independent |
| [09](STAGE-09.md) | Attack on a sale, from the published asset to the commission | TESTED, one way waits for a decision of the owner |
| [10](STAGE-10.md) | The earlier stages attacked again: consultations, contents, policies, licences, projects | TESTED |
| [11](STAGE-11.md) | Code and settings that act through somebody else | TESTED |
| [12](STAGE-12.md) | The papers behind an approval, and records opened by a share | TESTED |
| [13](STAGE-13.md) | The whole site in one download | TESTED |
| [14](STAGE-14.md) | The site works in somebody else's name | TESTED |
| [15](STAGE-15.md) | Past the guards, in a package or a message | TESTED |
| [16](STAGE-16.md) | A text that acts | TESTED |
| [17](STAGE-17.md) | What stands in no table | TESTED |
| [18](STAGE-18.md) | Who may do what | TESTED |
| [19](STAGE-19.md) | Closing review: every guard taken out once | TESTED |
| [20](STAGE-20.md) | The one owner: named on the server, not by the role | IMPLEMENTED, tested by ourselves |
| [21](STAGE-21.md) | The price of an award | IMPLEMENTED, tested by ourselves |
| [22](STAGE-22.md) | Who reads money | IMPLEMENTED, tested by ourselves |
| [23](STAGE-23.md) | Two people complete a deal | IMPLEMENTED, tested by ourselves |
| [24](STAGE-24.md) | What leaves the site, and what comes back | IMPLEMENTED, tested by ourselves. Merged |
| [25](STAGE-25.md) | A role is a request until the owner approved it | IMPLEMENTED, tested by ourselves |
| [26](STAGE-26.md) | Notes of the review of stage 25 | IMPLEMENTED, tested by ourselves |
| [28](STAGE-28.md) | One switch for the agents, and decisions on their work | IMPLEMENTED, tested by ourselves |
| [29](STAGE-29.md) | The states of sections and services | IMPLEMENTED, tested by ourselves |
| [30](STAGE-30.md) | The whole site, and no return by time | IMPLEMENTED, tested by ourselves |

Stage 27, notes of the review of stage 26, has no page of its own: see [where the work stands](RESUME.md).

Number 08 is left out, so that nobody takes a file here for **Stage 8**, which is the release gate and is open.

Stage 8 is open. The project is not ready for production.
