# Business rules

These are the rules the schema and the API are built around.

## People

One person has one account, keyed by a verified phone number. What they can do comes from memberships. The same person can own a home and also work for a service company. Company roles stack: one user can be a technician and an onboarding specialist.

A support admin is a platform flag on the user, not a company role. Several people can hold it. Another support admin grants it. There is no public signup. The first admin is created by `python -m ara.seed`.

## Properties

A property is a house, a complex, a building, or a unit.

- A house has no parent.
- A complex has no parent.
- A building's parent is a complex, or empty when the building stands alone.
- A unit's parent is a building.

An exact normalized address under the same parent is the same property. Do not create a second one.

A property can have managers and no owner. A manager can run the house, hire and unhire companies, accept a manager invitation, and invite another manager. A manager cannot create, remove, or change an owner membership.

An owner joins later by filing an ownership claim. A support admin confirms it. Managers can see the claim and cannot confirm, reject, or delete it. Knowing the address is not enough to become the owner.

Owner and manager memberships cover that property and the properties under it. A resident membership covers only that property. This version does not invite residents. The role exists so a later tenant request can use it.

## Onboarding

An onboarding specialist at a company creates a draft property, enters appliances, and sends one claim invite. Until SMS is connected, the API returns the invite token to the caller who created it. Accepting the invite is the approval. The invited person becomes the owner, the property becomes active, and the specialist can no longer edit it. Declining, or never answering, leaves the draft editable. There is no send-back step.

The company that created the draft stays hired. A hire is a roster entry. It does not open the property.

After the property is active, appliance edits belong to the owner, a property manager, or a support admin. Technicians and dispatchers do not add, remove, or change appliances.

## Appliances and catalog

An appliance is one physical unit. It has its own id, serial, photos, and history. It may point at one catalog model. A thousand identical dryers share one catalog row: specifications, user manuals, repair manuals, parts, common issues, average repair difficulty, and an average repair quote.

Support admins are the only people who write the catalog. A signed-in user can read it. That read is product knowledge. It does not open a house or an appliance history.

Make and model text stay on the unit so it can be recorded before a catalog match exists.

## Installations

Each stay at a property is an installation with `installed_at` and `removed_at`. An appliance is in one place at a time, so only one installation has an empty `removed_at`. A move closes that row and opens another. Pictures stay on the appliance.

The current house is the open installation. It is not a date stored on the appliance.

## History

Service history is an append-only event. Types: `created`, `installed`, `service_completed`, `note`, `transferred`, `removed`, `retired`, `correction`.

Completing a request writes one `service_completed` event. A second completion returns that same event and does not change the write-up or the money. Cancelling a request writes no event. The event points at the request. It does not copy the write-up or the amounts.

`installed_at` and `removed_at` on the installation are the dates of record for location.

## Jobs

The service request is the job. There is no separate job table until one request needs more than one visit.

A request names one hired company and one appliance. While it is `open`, `assigned`, or `in_progress`, that company can read that appliance, its pictures, and the owner-visible history, plus the address on the request. The company cannot read other appliances or another company's notes.

When the request is `completed` or `cancelled`, that live view closes. The company keeps the request: work summary, charge lines, tax, total, payment status, internal note, and the address and appliance snapshot taken when the request was created. The owner sees the summary and the charges on the history. The internal note stays with the company.

Charge lines are labor, part, fee, or discount. Amounts are integer minor units. The total is saved on the request.

Status `pending_approval` exists for a later resident flow. This version does not write it. Owners and managers create requests at `open`. The company queue shows requests from `open` onward.

## Companies

Company roles are `manager`, `dispatcher`, `technician`, and `onboarding_specialist`. A company manager grants them for that company. A dispatcher assigns a technician and does not edit appliances. The assigned technician completes the job.

A property may hire several companies. They do not share a workspace. Each writes only its own request, so one company cannot overwrite another's notes or prices. Shared appliance fields belong to the property.
