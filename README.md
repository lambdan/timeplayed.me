# How to run locally

- Make sure a docker volume exists for Postgres
- Make sure postgres has the database `storage_v2`
- Run `build-run.sh` in backend to fire up backend
- Run `npm run dev` to fire up frontend
    - Maybe edit `vite.config.ts` depending on where you wanna proxy api calls
