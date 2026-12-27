\getenv app_user POSTGRES_APP_USER
\getenv app_password POSTGRES_APP_PASSWORD
\getenv db_name POSTGRES_DB

BEGIN;
CREATE ROLE :"app_user" LOGIN;
ALTER ROLE :"app_user" PASSWORD :'app_password';
GRANT CONNECT ON DATABASE :"db_name" TO :"app_user";
GRANT USAGE, CREATE ON SCHEMA public TO :"app_user";
COMMIT;
