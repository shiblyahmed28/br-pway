# Known limits

What the system does not do, on purpose or because it is not worth the work now. None of these contradicts `docs/WORKFLOW.md`. Work that is still to be done is in `TODO.md`, not here.

## Stock and papers
- A damage report and a move between categories carry one item each. Several items need several papers.
- The damage and move screens take the quantity from the fullest places of the category; the person does not choose the shelf.
- A physical count covers free stock in bulk. Items followed by serial number or lot are not counted; BR has none.
- In the opening stock one rate is entered per item and category, for all its conditions.
- The kind of an attached paper (contract, inspection, challan) is not stored, only the file.
- The lines of a purchase requisition that is still a draft are replaced when it is edited. From the moment it is sent nothing is replaced.
- A transfer is ordered against a request of a store, not freely.

## Reports and mail
- The word "issue" in reports means stock given out for work. Transfers are in their own reports and in the ledger.
- The report preview shows the first 500 rows. The file holds all.
- The limits report shows what the rules said when the request was sent.
- An e-mail with a report is made when it leaves the queue. After a failure it is made again, so it may show newer figures.
- Reminders and the check for late monthly returns run once a day at 06:00.
- The Excel file of B.R.E/1730 has no page numbers. Excel files name the font Nirmala UI, which must exist on the computer that opens them.
- Past days in the daily figures do not know what was reserved then, so "below reorder level" of an old day can differ from what the screen showed.

## Messages
- No real SMS and no real push has been sent yet; both wait for their keys. Try `make sms-check` and `make push-check` first.
- Above the SMS limit of the day a message is not sent later either. The bell has it.

## People, map and connections
- A person with no BR role sees a page that says there is no dashboard.
- A person has a row in the list of people, not a page of their own.
- New track cannot be drawn on the map. Stations, details of a track and store areas can be corrected.
- There is no link to another personnel system or single sign-on.
- Mechanical and Electrical departments are not set up. Office levels are data, so they can be added later.
