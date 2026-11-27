# FOODIE AI — Customer Website + Admin Dashboard

React + Vite customer ordering prototype with a separate React admin dashboard and an Express backend using a local JSON file database.

## Included
- Existing customer-facing FOODIE AI experience retained: Discover, AI food finder, group voting, cart, insights, 12-module demo, wishlist, reviews, coupons, notifications, dark mode, loyalty and support.
- 150 seeded menu records (28 original records + 122 additional records; some are variants/portion entries).
- Separate admin route at `http://localhost:5173/admin`.
- Admin login, overview metrics, menu create/update availability/delete, order status management, coupon create/activate/pause, reviews, registered customer list and support request management.
- Express API at `http://localhost:5000/api`.
- Local JSON database at `server/data/foodie-db.json`, automatically created on first server start. Seed data: `server/data/menu.seed.json`.
- Demo checkout only. No card data or real payment collection.

## Requirements
- Node.js 20+ recommended
- npm
- Internet for first dependency install (npm packages)

## Windows setup
1. Extract the ZIP into a NEW folder. Do not overwrite your old working project.
2. Open Command Prompt in the extracted `foodie-ai-prototype` folder.
3. Run:

   ```bash
   npm install
   npm run install:all
   npm run dev
   ```

4. Customer website: `http://localhost:5173`
5. Admin dashboard: `http://localhost:5173/admin`
6. Keep the terminal running. Press `Ctrl + C` to stop both servers.

## Demo admin credentials
- Email: `admin@foodie.ai`
- Password: `foodie123`

Change these in `server/.env` (copy from `.env.example`) before sharing the project. This is a classroom/demo login, not production-grade authentication.

## Local JSON storage
- Backend records are stored in `server/data/foodie-db.json`.
- The backend creates this file automatically and seeds menu data on first start.
- Back up this file to preserve admin-side orders/menu/coupons/reviews/support data.
- Customer browser preferences, local cart/wishlist and the demo customer token remain in browser `localStorage`. Account records and password hashes are in the server JSON database.
- Backend data is local to this laptop and is not synced across devices.

## Important limitations
- Admin auth uses a simple in-memory demo token; restart the server and sign in again. Do not expose this API publicly.
- Customer registration/login now uses the JSON backend. Passwords are stored as salted PBKDF2 hashes (not plaintext); customer sessions are in-memory demo tokens and expire when the server restarts. This is not production-grade authentication.
- Admin menu edits are stored in the backend JSON database. The customer menu fetches active items from the backend and refreshes automatically about every 15 seconds. Unavailable/deleted items are not shown to customers.
- Group voting uses persistent JSON-backed rooms and two-second polling so members on multiple devices can see votes and shared-cart changes. This is near-real-time polling, not WebSocket push.
- Existing customer order checkout sends a copy of each demo order to the backend so the admin Orders page can manage its status. Browser-side order history remains local to the customer's browser.
- Customer reviews and support requests are also submitted to the backend when it is running; local browser history remains available.
- Payment is simulated; no gateway is connected and no money is charged.
- Forecasting is an illustrative moving average, not a trained/validated ML model.
- This is an academic prototype, not production-ready software.

## API health check
Open `http://localhost:5000/api/health`. It should report `status: ok` and `storage: local-json`.


## Combined demo build additions
- Customer accounts: JSON-backed registration/login with PBKDF2 password hashes.
- Customer menu: fetched from the server JSON database; admin menu changes appear on refresh.
- Multi-device group ordering: create/join a room, vote, and share a cart. The browser polls every 2 seconds; no Socket.IO service is required.
- Group checkout creates a demo order in the shared order database. No payment is collected.
- Group room data persists in `server/data/foodie-db.json`.

### Multi-device group test
1. Start the app and open `http://localhost:5173` on two devices connected to the same Wi-Fi.
2. On the host computer, use the computer's LAN IPv4 address instead of `localhost` on the second device (for example `http://192.168.x.x:5173`). The app automatically uses that same host name for API requests.
3. Create a room on device one and enter the displayed room code on device two.
4. Vote/add dishes on either device; changes should appear on the other within about 2 seconds.
5. For the API to be reachable from other devices, set Vite host to `0.0.0.0` (already configured) and ensure Windows Firewall permits Node.js on the private network. The API CORS setting is permissive for this local demo.

This remains a college demonstration, not a production deployment. In-memory login tokens reset when the API restarts; no real payment gateway, delivery GPS, or trained ML forecasting model is included.
