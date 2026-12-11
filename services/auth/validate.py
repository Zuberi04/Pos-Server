from re import compile

from utils.stmt import read_stmt
from database.models import AdminUser, Users
from services.auth.token import auth_token
from services.auth.otp import gen_otp


class ValidateCreds:
    def __init__(self):
        self.r_matches = {
            "password": compile(
                r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[!@#$%^&*()_+={}\[\]|\\:;\"'<>,.?/~`\-]).{8,}$"
            ),
            "email": compile(r"[A-Za-z0-9\@/a-z\./a-z/]"),
            "fullnames": compile(r"[A-Za-z]"),
        }
        self.user_m = (AdminUser, Users)

    async def clean_credentials(self, creds: dict):
        from utils.extras import clean_data

        print("Credentials received: \n", creds)
        creds = clean_data(creds, flag="auth")
        for k in self.r_matches.keys():
            if k in creds:
                if not self.r_matches[k].fullmatch(creds[k]):
                    if not self.r_matches[k].match(creds[k]):
                        return {
                            "error": f"Missing or Invalid format for {k.capitalize()}"
                        }
        return await self.validate_authentication(creds)

    @staticmethod
    def auth_error(err: str = "invalid"):
        return {"error": f"Authentication {err}"}

    async def validate_authentication(self, creds: dict, stmt: dict | None = None):
        async def check_if_user_update(creds: dict):
            if creds[k] != stmt[k]:
                if self.r_matches.keys() != creds.keys():
                    if not "password" in creds:
                        return await self.add_sub_client(creds)
                if not self.hash_or_compare(creds["password"], stmt["password"]):
                    return self.auth_error("invalid-password")
            return None

        for m in self.user_m:
            stmt = await read_stmt.read_stmt(
                m, creds["email" if "email" in creds else "id"]
            )
            if stmt:
                print(f"Checking through creds values for stmt: {stmt}")
                for k in self.r_matches:
                    if k in creds and stmt:
                        if k == "password":
                            if not self.hash_or_compare(creds[k], stmt[k]):
                                if not "reset" in creds or not creds["reset"]:
                                    return self.auth_error("password")
                                elif m.__tablename__ == "users":
                                    creds[k] = self.hash_or_compare(creds[k])
                                    return await auth_token.generate_token(
                                        await read_stmt.update_db_entries(
                                            await read_stmt.read_stmt(
                                                m, creds["email"], flag="upd"
                                            ),
                                            creds,
                                        )
                                    )
                            creds[k] = self.hash_or_compare(creds[k])
                        elif isinstance(creds[k], type(stmt[k])):
                            r = await check_if_user_update(creds)
                            if r:
                                return r
                if "token" in creds:
                    token = await auth_token.validate_token(creds)
                    if token:
                        return token
                elif m.__tablename__ == "users":
                    return await auth_token.generate_token(creds)
                return await self.validate_otp(creds, stmt)
        if self.r_matches.keys() == creds.keys() and not stmt:
            return await self.sign_up_user(creds)
        return self.auth_error("non-exist")

    async def validate_otp(self, creds: dict, stmt: dict):
        creds["otp"] = gen_otp.check_if_validate_or_create(creds, stmt)
        if not isinstance(creds["otp"], dict):
            return auth_token.generate_token(
                await read_stmt.update_db_entries(
                    await read_stmt.read_stmt(AdminUser, stmt["id"], flag="upd"),
                    creds,
                )
            )
        return creds["otp"]

    async def sign_up_user(self, creds: dict):
        creds["password"] = self.hash_or_compare(creds["password"])
        creds["otp"] = gen_otp.check_if_validate_or_create(creds)
        return auth_token.generate_token(
            await read_stmt.write_items_to_db(AdminUser, creds)
        )

    @staticmethod
    async def add_sub_client(user: dict):
        from utils.rel import relshp

        user[relshp.check_if_model_contains_relations(Users)[1]] = user["id"]
        del user["id"]
        return await read_stmt.write_items_to_db(Users, user)

    @staticmethod
    def hash_or_compare(password: str, db_pass: str = None):
        from bcrypt import checkpw, hashpw, gensalt

        if db_pass:
            return checkpw(password.encode("utf-8"), db_pass.encode("utf-8"))
        return hashpw(password.encode("utf-8"), salt=gensalt()).decode("utf-8")


auth_validate = ValidateCreds()
