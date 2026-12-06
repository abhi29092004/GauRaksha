# Product

<!-- impeccable:product-schema 1 -->

## Platform
web

## Users
Farm owners use GauRaksha to manage herd records and farm operations. Initial
accounts are private to one farm; team sharing is not part of the confirmed
scope.

## Product Purpose
Provide one workspace for cattle records, health screening, veterinary
consultations, milk readings, and farm finances.

## Positioning
Not yet confirmed beyond the existing combination of farm-management workflows.

## Operating Context
The application has a React/Vite frontend and a FastAPI/SQLAlchemy backend.
The current local database is SQLite. The main workflows are Dashboard, Health,
Vet, Milk, and Finance.

## Capabilities and Constraints
- Each signup creates a separate farm with one owner.
- The application has no privileged website-operator role for viewing farm
  records. Server and database administrators can still access stored data and
  require separate operational controls.
- Existing records are preserved but remain isolated until deliberately
  assigned to an owner.
- Signup collects the user's full name, email, phone, farm name, and password.
  Contact details are private and are not published as public support details.
- Existing application pages must use authenticated, farm-scoped backend data.
- Farm-team sharing and public support contact details are undecided.

## Brand Commitments
The existing GauRaksha name and interface identity remain in place.

## Evidence on Hand
The current backend models cattle, health records, milk tests, veterinary
consultations, finance records, and buyers. The backend README documents the
existing API and its lack of account and farm-level isolation.

## Product Principles
- Keep each farm's operational records private from other farm accounts.
- Preserve existing records without exposing them to the first new registrant.
- Keep personal contact details private unless the user explicitly shares them.
- Show operational data from authenticated backend records, not fabricated
  fallback values.
