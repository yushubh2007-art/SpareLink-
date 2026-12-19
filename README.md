# SpareLink — Competition MVP

A web prototype for discovering industrial spare parts listed by nearby factories, dealers and repair shops.

## Included features
- Factory / Dealer / Repair Shop registration and login
- Demo accounts and sample industrial inventory
- Add spare-part listings
- Search by part name, model number, category and city
- Supplier and location details on inventory cards
- Request a part and review/approve/reject incoming requests
- Dashboard statistics
- SQLite database created automatically

## Run locally (Windows)
1. Install Python 3.10 or newer.
2. Extract this folder.
3. Open Command Prompt in the `sparelink` folder.
4. Create a virtual environment:
   ```bat
   py -m venv .venv
   .venv\Scripts\activate
   ```
5. Install dependencies:
   ```bat
   pip install -r requirements.txt
   ```
6. Start the server:
   ```bat
   uvicorn app.main:app --reload
   ```
7. Open http://127.0.0.1:8000

## Demo login
- Email: `amit@demo.com`
- Password: `demo123`

Other seeded users:
- `neha@demo.com` / `demo123` (Dealer)
- `ravi@demo.com` / `demo123` (Repair Shop)

## API docs
When the server is running, open http://127.0.0.1:8000/docs

## Important prototype limitations
- Demo data is local to the machine; it is not a live industrial network.
- Password hashing is a simple prototype placeholder, not production-grade authentication.
- Session tokens are stored in the SQLite database; logout on the client removes the local token but does not revoke it server-side.
- No real-time stock synchronization, map/geocoding integration, payment, delivery, email/WhatsApp notifications, or AI matching yet.
- Supplier location is currently a text city/area field, not GPS-verified distance.
- Do not use with real sensitive business data until authentication, authorization, validation, backups and deployment security are hardened.

## Suggested competition demo
1. Sign in as `amit@demo.com` and search for `6205-2RS`.
2. Log out and sign in as `neha@demo.com` to show the dealer inventory.
3. Add a new part listing.
4. Sign in as Amit again and request a part listed by Neha.
5. Sign back in as Neha and approve the incoming request.

## Next development milestones
1. Add supplier verification and contact/phone sharing with consent.
2. Add map-based distance sorting using verified coordinates.
3. Add image upload and QR/barcode scanning.
4. Improve authentication and roles, add audit history and stock reservation.
5. Deploy to a cloud host with PostgreSQL and HTTPS.
