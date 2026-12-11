import datetime
from typing import Any

from database.config import create_db
from utils.extras import run_in_thread_pool, MODELS, TS_FLAGS, clean_str


class ReadStatements:
    def __init__(self):
        self.ts_flags = TS_FLAGS
        self.flags = {"flag": ("non-assets", "assets"), "mode": ("cash", "mpesa")}

    @run_in_thread_pool
    async def read_stmt(
        self,
        model: Any,
        query: Any = None,
        column: str = None,
        flag: str = None,
        stmts: Any = None,
    ):
        from sqlalchemy import select

        def check_if_uuid(q):
            from uuid import UUID

            try:
                return UUID(q)
            except Exception:
                return None

        async with create_db() as db:
            if not query and not column:
                stmts = await db.scalars(select(model))
                stmts = stmts.all()
            else:
                for col in model.__table__.c:
                    if column:
                        if col.key == column:
                            return await db.scalars(
                                select(col).select_from(model.__table__)
                            )
                    else:
                        stmts = await db.scalars(
                            select(model).where(
                                check_if_uuid(query)
                                and col == await self.convert_id(query)
                                if col.key.find("id") != -1
                                else col.type.python_type == type(query)
                                and col == query
                            )
                        )
                        stmts = stmts.all() if not flag else stmts.first()
                        if stmts:
                            if isinstance(stmts, list) and len(stmts) == 1 or flag:
                                return (
                                    await self.read_stmt_to_dict(stmts[0])
                                    if not flag
                                    else stmts
                                )
                            break
            if stmts:
                return [await self.read_stmt_to_dict(s) for s in stmts]
            return None

    def check_if_within_flag(self, k: str, v: Any):
        if k in self.flags:
            if clean_str(v) not in self.flags[k]:
                return self.flags[k][0]
        return v

    @staticmethod
    @run_in_thread_pool
    def read_stmt_to_dict(stmt: Any):
        if stmt:
            if not isinstance(stmt, dict):
                from sqlalchemy import inspect

                try:
                    return {
                        c.key: getattr(stmt, c.key)
                        for c in inspect(stmt, raiseerr=ValueError).mapper.column_attrs
                    }
                except ValueError:
                    return {
                        clean_str(col.key): getattr(stmt, col.key, None)
                        for col in stmt.__table__.c
                    }
            return stmt
        return None

    @staticmethod
    @run_in_thread_pool
    def convert_id(id: Any):
        from database.models import GUID

        return GUID().process_result_value(id)

    @run_in_thread_pool
    async def write_items_to_db(self, model: Any, data: dict):
        mod = model()
        async with create_db() as db:
            for col in mod.__table__.c:
                if col.key in data and col.key != "id":
                    try:
                        if isinstance(data[col.key], col.type.python_type):
                            setattr(
                                mod,
                                col.key,
                                self.check_if_within_flag(col.key, data[col.key]),
                            )
                    except NotImplementedError:
                        setattr(mod, col.key, data[col.key])
            db.add(mod)
            await db.commit()

            return await self.update_audits(
                model, data, await self.read_stmt_to_dict(mod)
            )

    @run_in_thread_pool
    async def update_audits(
        self, model: Any, data: dict, record: dict, prev: dict = None
    ):
        if isinstance(model, str):
            from services.pos.audits import audit_log

            if not "user_id" in data:
                from utils.rel import upd

                data["user_id"] = await upd.find_user_id(
                    record, (model,) if not isinstance(model, str) else None
                )
                if data["user_id"]:
                    await audit_log.add_audit_log(record, data["user_id"], model, prev)
        else:
            if model in MODELS:
                for c in model.__table__.c:
                    if c.key in data:
                        del data[c.key]
                return await self.update_audits(model.__name__, data, record, prev)
        return await self.delete_unneeded_data(record)

    @run_in_thread_pool
    async def update_db_entries(self, stmt: Any, record: dict):
        print(f"Updating model with record: \n\t{record}")
        async with create_db() as db:
            model = await db.merge(stmt)
            for col in model.__table__.c:
                prev = getattr(model, col.key)
                if col.key != "id" and col.key in record and record[col.key]:
                    if not isinstance(prev, (float, int)):
                        if isinstance(record[col.key], type(prev)):
                            setattr(
                                model,
                                col.key,
                                self.check_if_within_flag(col.key, record[col.key]),
                            )
                    else:
                        setattr(
                            model,
                            col.key,
                            (
                                record[col.key]
                                if not isinstance(record[col.key], str)
                                else prev + float(record[col.key])
                            ),
                        )
                else:
                    setattr(
                        model,
                        col.key,
                        (
                            prev
                            if not col.key.startswith("upd")
                            else datetime.datetime.now()
                        ),
                    )
            await db.commit()
            await db.refresh(model)
            return await self.update_audits(
                model,
                record,
                await self.read_stmt_to_dict(model),
                await self.read_stmt_to_dict(stmt),
            )

    @run_in_thread_pool
    async def delete_unneeded_data(
        self, data: dict, flags: tuple = ("otp", "password")
    ):
        data = {k: data[k] for k in data.keys() if k not in flags}
        for k in data.keys():
            if k.endswith("id"):
                data[k] = await self.convert_id(data[k])
            elif isinstance(data[k], datetime.datetime):
                data[k] = data[k].isoformat()
        return data

    @run_in_thread_pool
    async def check_if_data_found_in_child(self, data: list, model: Any, record: dict):
        for d in data:
            for m in MODELS:
                if m != model:
                    res = await self.read_stmt(m, d["id"])
                    if res:
                        res = [res] if not isinstance(res, list) else res
                        for r in res:
                            for k in record.keys():
                                if upd.check_if_k_flag(k):
                                    if isinstance(record[k], str):
                                        if k in r and clean_str(record[k]) == clean_str(
                                            r[k]
                                        ):
                                            return await self.read_stmt(
                                                model, d["id"], flag="upd"
                                            )
        return print(
            "Returning [NONE] since no value was found matching update in child!!"
        )

    @run_in_thread_pool
    async def check_if_values_upd(
        self, data: list | dict, nxt: dict, model: Any, flag: bool = False
    ):
        if data:
            data = [data] if not isinstance(data, list) else data
            for d in data:
                for k in nxt.keys():
                    if flag or upd.check_if_k_flag(k):
                        if isinstance(nxt[k], str):
                            if k in d and clean_str(d[k]) == clean_str(nxt[k]):
                                return await self.read_stmt(model, d["id"], flag="upd")
                if data[0].keys() == nxt.keys():
                    return await self.check_if_values_upd(data, nxt, model, True)
            return await self.check_if_data_found_in_child(data, model, nxt)
        return None

    @run_in_thread_pool
    async def check_if_update_or_new_entry(
        self, data: dict, model: Any, out: str = None, flag: bool = False
    ):
        for k in data.keys():
            if k in find_fit_model.collect_cols(model):
                if k != out and isinstance(data[k], str):
                    if flag or k.endswith("_id") != -1:
                        upd = await self.check_if_values_upd(
                            await self.read_stmt(model, data[k]), data, model
                        )
                        if upd:
                            return upd
        return (
            await self.check_if_update_or_new_entry(data, model, out, True)
            if not flag
            else None
        )

    @staticmethod
    @run_in_thread_pool
    async def delete_user(id: str, stmt: Any):
        from r_services.service import r_service

        with create_db() as db:
            await r_service.invalidate_cache(id)
            db.delete(stmt)
            db.commit()
            return {"message": "Success deleting all your data!!"}


read_stmt = ReadStatements()
from utils.find_fit import find_fit_model
from utils.rel import upd
