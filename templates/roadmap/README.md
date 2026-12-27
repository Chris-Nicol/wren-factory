# Roadmap template

The standard roadmap artefact. Each app keeps one in its own Claude project; the director comments on it in Claude, and agents update it through its database.

- **Board.** Now, Next and Later columns. A column says where the work is: Now is being built or tested, Next is being shaped or drafted, Later is not started. A ticket's position in its column is its priority; drag to reorder.
- **Names.** Short: four words and 28 characters at most, naming the thing. The edit panel says so when a name runs long. Threads are named after the ticket: `Idea: {name}`, `Build: {name}`, `Review: {name}`.
- **Suggested.** New findings (from the signal agent or the weekly critic) land in an inbox with their evidence. The director adds them to a column or dismisses them.
- **Tickets.** A name, a short description and the issue link, edited with the pencil in a panel that saves as you type. The panel also holds the context and evidence.
- **Status.** A read-only mirror of the issue's stage label, with a Needs you flag for the repo's question label. Shipped tickets fold into a dated Shipped list.
- **Start and Test.** A ticket moves itself as its work does. Start opens its idea thread in the app's project and marks it Shaping. It moves to Now when the build starts. Once it is released it shows Ready to test, with two buttons: Done closes it in one tap, and Test opens its test thread, where it closes when the director says so. Either way it joins Shipped. All three buttons work by sending a comment to Claude, so they need the page open on claude.ai.
- **Lessons.** What an app's agents learnt from its weekly signal run, with the evidence behind each and the last run's result. The director strikes a lesson to stop it being used. Shown only once signals have run.
- **Look.** Daybreak: Plus Jakarta Sans, white cards, small-capital section titles with a quiet line icon, the sky gradient on the summary bar, teal for what is moving, in review or shipped, pink for what needs a person, and a glow only on Now. A ticket shows one pill at a time. It follows light and dark mode.

## Starting a roadmap for an app

Run the `stamp-roadmap` skill (`skills/stamp-roadmap/`). It publishes the page with `db`, writes `meta/config`, seeds the repo's open `roadmap` issues into Next and registers the roadmap for the hourly sweep. Then add the artefact to the app's Claude project. `SCHEMA.md` lists every field and who writes it.

Agents never edit the HTML to change the roadmap; they write to the database. To change how every roadmap looks or works, change `index.html` here and republish each roadmap from it.
