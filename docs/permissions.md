# Permissions

The API checks every private route. Flutter hiding a control is a convenience.

| Caller | Result |
|---|---|
| No token, or a bad token | 401 |
| Signed in, not allowed | 403 |
| Row does not exist | 404 |

Lists are filtered in the database to rows the caller is allowed to see.

## Routes without a user

- `GET /health`
- `POST /auth/otp/start`
- `POST /auth/otp/verify`
- `POST /auth/refresh`

## Property

An owner or manager membership on a property covers that property and everything under it. A resident membership covers only that node.

Those people can read the property, its appliances, installations, pictures, and owner-visible history. Owners and managers can edit appliances, invite managers, hire and unhire companies, and create requests. Managers cannot create, remove, or change an owner. They cannot confirm or reject an ownership claim.

A support admin can do all of the above, and can confirm ownership claims, grant another support admin, and edit the catalog.

A hired company cannot read the property just because it is hired.

## Appliances

Edit (create, change, note, transfer, replace, remove, pictures that are not part of a job):

- support admin
- owner or manager of the property where the unit is installed, including a manager of a parent property
- onboarding specialist of the company that created the property, and only while that property is still a draft

A technician or dispatcher cannot edit an appliance, even during a job. A photo or note from the visit is stored on the request.

Read the live appliance and its history:

- anyone who can read the property
- an onboarding specialist while the property is a draft they created
- a member of a company that has a request for that appliance in `open`, `assigned`, or `in_progress`

After the request is `completed` or `cancelled`, the company cannot read the appliance or its history. They can still read their own request, including pictures attached to that request, the snapshot, the charges, and the internal note.

## Catalog

Any signed-in user can read catalog models, manuals, parts, issues, and the stored averages. This stays true after a job closes. It does not reopen a house.

Only a support admin can create or change catalog rows.

## Requests

Create: owner or manager of the property. The company must be hired on that property or on a parent. The appliance must be installed there.

Assign: dispatcher or manager of that company, to a technician of that company.

Complete: the assigned technician, or a support admin. The first completion saves the write-up, the lines, and one history event. A second completion returns that event and does not write again.

Read a request: members of that company, owners and managers of the property, and support admins. Another company cannot read it. Callers outside the company receive `internal_note` as null.

Cancel: owner or manager, while the request is `open` or `assigned`. No history event is written.

## Tests that must keep passing

`backend/tests/test_access.py` covers a stranger, another property, another company, the draft cutoff for onboarding, a manager with no owner, ownership claims, catalog writes, and a second completion. Add a case when you add a private route. Do not delete a case to make a new feature pass.
