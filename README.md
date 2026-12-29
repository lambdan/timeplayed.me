# How to run locally

1. Create `backend/docker-compose.yml` with the backend, Postgres and Redis. `docker-compose.yml` in this folder is an example, the env variables are in `backend/README.md`
2. Run `make dev` in `backend/` to build and start the backend. It creates the tables by itself, or see `backend/README.md` to restore a backup
3. Run `npm ci` and `npm run dev` in `frontend/` to start the frontend
    - It uses the backend on `localhost:8000`, change it in `vite.config.ts`
