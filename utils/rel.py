import re
from sqlite3 import IntegrityError

from utils.find_fit import find_fit_model, Any, MODELS, TS_FLAGS, clean_str
from utils.stmt import read_stmt
from utils.cog_pricing import est_price


class FindRelationBtwData:
    def __init__(self):
        self.models = MODELS
        self.user_rel_m = ("inventory", "expense", "operation")

    async def check_if_rel_is_needed(self, record: dict, mod: dict):
        print("Checking data relshp before inserting to actual model!!")
        if mod["m"].__name__.endswith("tory") and not "amount" in record:
            record = est_price.calculate_cog_from_r_price(record)
        exist = await self.check_if_relshp_v_exist(mod["m"], record)
        if exist:
            return await self.write_to_dependency(record, mod)
        tn, key = self.check_if_model_contains_relations(mod["m"])
        wrote = await self.find_belongs_to(tn, record, mod["m"])
        if "id" in wrote:
            record[key] = wrote["id"]
            if self.check_if_rel_model_req_upd(
                record,
                wrote,
                await read_stmt.read_stmt_to_dict(
                    await read_stmt.check_if_update_or_new_entry(record, mod["m"])
                ),
            ):
                wrote.update(
                    self.raise_if_db_error(
                        await self.update_write_or_return(mod["m"], record)
                    )
                )
        return wrote

    @staticmethod
    def check_if_model_contains_relations(model: Any):
        for col in model.__table__.c:
            if col.foreign_keys:
                for fk in col.foreign_keys:
                    return (fk.column.table.name, col.key)
        return None

    @staticmethod
    def raise_if_db_error(wrote: Any) -> dict:
        if not wrote or not "id" and not "error" in wrote:
            raise ValueError(f"Failed to write to db: {wrote}")
        return wrote

    async def write_to_dependency(self, record: dict, model: dict):
        wrote = self.raise_if_db_error(
            await self.update_write_or_return(model["m"], record)
        )
        if "id" in wrote:
            if upd.return_keys(record.keys()) == upd.return_keys(
                find_fit_model.collect_cols(model["m"])
            ):
                checked = self.calc_catalog_stock_if_not_found(record, model)
                if checked:
                    record = checked
            for m in self.models:
                if m != model["m"]:
                    rel = self.check_if_model_contains_relations(m)
                    if (
                        rel[0] in find_fit_model.clean_m_names(model["m"])
                        and [
                            k
                            for k in record.keys()
                            if clean_str(k)
                            in upd.return_keys(find_fit_model.collect_cols(m))
                        ]
                    ) or rel[-1] in wrote:
                        if self.check_if_rel_model_req_upd(
                            record,
                            wrote,
                            await read_stmt.read_stmt_to_dict(
                                await read_stmt.check_if_update_or_new_entry(record, m)
                            ),
                        ):
                            infer = await find_fit_model.find_similarity_in_columns(
                                record,
                                (model["m"],),
                                rel[-1] if not rel[-1] in wrote else rel[0],
                            )
                            while isinstance(infer, tuple) and infer[0]["m"] != m:
                                infer = await find_fit_model.find_similarity_in_columns(
                                    record,
                                    (
                                        model["m"],
                                        infer[0]["m"],
                                    ),
                                    rel[-1] if not rel[-1] in wrote else rel[0],
                                )
                            if isinstance(infer, tuple):
                                if not rel[-1] in wrote:
                                    infer[-1][rel[-1]] = wrote["id"]
                                wrote.update(
                                    self.raise_if_db_error(
                                        await self.update_write_or_return(
                                            infer[0]["m"], infer[-1]
                                        )
                                    )
                                )
        return wrote

    @staticmethod
    def check_if_rel_model_req_upd(inc: dict, update: dict, r_data: dict | None):
        def collect_prev_bfr_upd(prev: dict = dict()):
            for i in inc.keys():
                if i in update:
                    if isinstance(update[i], int) or i == "price":
                        prev[i] = (
                            update[i] - float(inc[i]) > update[i]
                            if isinstance(inc[i], str)
                            else True
                        )
            return prev

        if not "flag" in inc or not inc["flag"]:
            if r_data:
                prev = collect_prev_bfr_upd()
                if prev:
                    for k in inc.keys():
                        if k in prev:
                            if isinstance(update[k], (float, int)):
                                for p in prev.keys():
                                    if not prev[p]:
                                        if p in r_data:
                                            f_keys = upd.collect_foreign_keys()
                                            for x in f_keys.keys():
                                                if x in update:
                                                    if update[x] == r_data["id"]:
                                                        if r_data[p] > update[p]:
                                                            if float(inc[p]) > 0:
                                                                if (
                                                                    r_data[p] * 0.8
                                                                    >= update[p]
                                                                ):
                                                                    return False
                                                    elif float(inc[p]) > 0:
                                                        if update[p] * 0.1 < r_data[p]:
                                                            return False
                                return True
            return True
        return False

    @staticmethod
    def calc_catalog_stock_if_not_found(record: dict, mod: dict):
        def collect_all_stock_rel(k: str, value: int, res: set = set()):
            for x in record.keys():
                if (
                    find_fit_model.check_if_a_compares_b(clean_str(k), clean_str(x))
                    and record[x] != value
                ):
                    res.add(x)
            return len(res)

        for k in mod["k"]:
            for x in k.keys():
                if isinstance(record[k[x]], int) and "stock" in x:
                    if not collect_all_stock_rel(k[x], record[k[x]]):
                        record["shelf_stock"] = record[k[x]] * 0.25
                        record["min_stock"] = record["shelf_stock"] * 0.1
                    return record
        return None

    async def find_belongs_to(self, tn: str, record: dict, mod: Any):
        if tn.endswith("tory"):
            record = est_price.calculate_cog_from_r_price(record)
        for model in self.models:
            if tn in find_fit_model.clean_m_names(model):
                infer = await find_fit_model.find_similarity_in_columns(
                    record, (mod,), tn
                )
                while isinstance(infer, tuple) and infer[0]["m"] != model:
                    print(f"Recursing due inquality model: {infer[0]['m']}: {model}")
                    infer = await find_fit_model.find_similarity_in_columns(
                        record,
                        (
                            infer[0]["m"],
                            mod,
                        ),
                        tn,
                    )
                return (
                    self.raise_if_db_error(
                        await self.update_write_or_return(model, infer[-1])
                    )
                    if isinstance(infer, tuple)
                    else infer
                )
        return None

    @staticmethod
    async def check_if_relshp_v_exist(model: Any, record: dict):
        for k in record.keys():
            if k.endswith("id"):
                if k in find_fit_model.collect_cols(model):
                    if record[k] in [
                        id for id in await read_stmt.read_stmt(model, column=k)
                    ]:
                        return True
        return False

    async def update_write_or_return(self, model: Any, record: dict):
        try:
            update = await upd.check_if_update(record, model, model.__tablename__)
            if update:
                if isinstance(update, tuple):
                    return await read_stmt.update_db_entries(update[0], update[1])
                return update
            return await read_stmt.write_items_to_db(model, record)
        except IntegrityError as e:
            raise ValueError(e)
            # return await self.check_if_rel_is_needed(record, model)


relshp = FindRelationBtwData()
import time


class FindUpdate:
    def __init__(self):
        self.models = MODELS
        self.ts_flags = TS_FLAGS
        self.user_flags = ("users", "admins")
        self.tn_flags = ("catalog", "product")

    def collect_foreign_keys(self, f_keys: dict = {}):
        for m in self.models:
            rel = relshp.check_if_model_contains_relations(m)
            if not rel[-1] in f_keys:
                f_keys[rel[-1]] = [rel[0]]
            elif rel[0] not in f_keys[rel[-1]]:
                f_keys[rel[-1]].append(rel[0])
        return f_keys

    def return_keys(self, keys: set):
        return {clean_str(k) for k in keys if self.check_if_k_flag(k)}

    async def check_if_update(self, record: dict, model: Any, tn: str):
        exist = await read_stmt.check_if_update_or_new_entry(record, model)
        print(f"Exist with values: {exist}")
        if exist:
            prev = await read_stmt.read_stmt_to_dict(exist)
            inqs = await self.find_how_update_occurs_btw_record_prev(prev, record, tn)
            if inqs:
                if isinstance(inqs, tuple):
                    inqs, record = inqs
                    if not isinstance(inqs, str):
                        for k in record.keys():
                            if k in inqs and isinstance(record[k], (float, int)):
                                record[k] = (
                                    inqs[k] + str(record[k])
                                    if len(inqs[k]) == 1
                                    else inqs[k]
                                )
                    return (exist, record)
                return inqs
            return prev
        return None

    @staticmethod
    def compare_ts(r: dict, p_rec: dict):
        def ts(micro: int = 1000):
            from datetime import timedelta, datetime

            return datetime.now() - timedelta(microseconds=micro)

        if r:
            if r["updated"] and p_rec["updated"]:
                if r["updated"] > p_rec["updated"]:
                    if r["updated"] > ts():
                        if p_rec["updated"] > ts():
                            return None
                elif p_rec["updated"] > ts():
                    return None
        elif p_rec["updated"] and p_rec["updated"] > ts() or p_rec["created"] > ts():
            return None
        return "update"

    def find_equality_of_keys(self, prev: dict, record: dict) -> tuple[str]:
        def collect_within_keys(count: int = 0):
            for k in prev.keys():
                if self.check_if_k_flag(k) and k in record:
                    count += 1
            return count

        if prev.keys() != record.keys():
            if "id" in record:
                from uuid import UUID

                try:
                    if UUID(str(record["id"])):
                        if record["id"] == prev["id"]:
                            if len(self.return_keys(prev.keys())) > len(
                                self.return_keys(record.keys())
                            ):
                                return ("update", "deduct", "child")
                            elif (
                                len(self.return_keys(prev.keys()))
                                > collect_within_keys()
                            ):
                                return ("update", "deduct", "child")
                            return ("update", "deduct", "parent")
                        elif len(prev.keys()) > collect_within_keys():
                            if (
                                len(self.return_keys(prev.keys()))
                                > collect_within_keys()
                            ):
                                return ("deduct", "child")
                            return ("update", "deduct", "child")
                        return ("update", "deduct", "parent")
                except Exception as e:
                    print(f"Error of value: \n\t{e}")
            if self.return_keys(prev.keys()) != self.return_keys(record.keys()):
                if len(prev.keys()) > collect_within_keys(0):
                    if len(self.return_keys(prev.keys())) < collect_within_keys(0):
                        return ("update", "deduct", "parent")
                return ("update", "deduct", "child", "parent")
        return ("replace", "update", "deduct", "child", "parent")

    async def find_how_update_occurs_btw_record_prev(
        self,
        prev: dict,
        nxt: dict,
        tn: str,
        flag: tuple = ("child", "parent"),
        inq: tuple = None,
    ):
        form = self.find_equality_of_keys(prev, nxt)
        print("Form of update received: ", form)
        for m in self.models:
            if tn not in find_fit_model.clean_m_names(m):
                rel = relshp.check_if_model_contains_relations(m)
                for f in form:
                    if f in flag and (
                        rel[0] == tn
                        or (
                            tn not in self.collect_foreign_keys()[rel[-1]]
                            and rel[-1] in prev
                        )
                    ):
                        inqs = await self.find_how_update_occurs_btw_rels(
                            nxt,
                            prev,
                            (
                                tuple(x for x in form if x not in flag or x != f)
                                if flag in form
                                else form
                            ),
                            tn,
                            m,
                            await read_stmt.read_stmt_to_dict(
                                await read_stmt.check_if_update_or_new_entry(
                                    nxt, m, flag=False
                                )
                            ),
                        )
                        if inqs:
                            if inq:
                                if inqs != inq:
                                    raise ValueError(
                                        f"Error, {inqs} and {inq} do not compare!"
                                    )
                                return inq
                            inq = inqs
        return inq

    @staticmethod
    async def update_conflict_to_audit_logs(
        act: dict, prev: dict, tn: str, extra: dict = None, flag: str = None
    ):
        await read_stmt.update_audits(tn, act, prev, extra)
        return {"error": f"{flag} confilct occurred btw updates!!"}

    def check_if_k_flag(self, k: str):
        return not k.startswith(self.ts_flags) and not k.endswith("id")

    def check_if_miss(self, prev: dict, rec: dict, extra: dict, form: str):
        if form == "child":
            for e in extra.keys():
                if self.check_if_k_flag(e):
                    if not isinstance(extra[e], (float, int)):
                        if isinstance(extra[e], str):
                            for k in rec.copy().keys():
                                if self.check_if_k_flag(k):
                                    if isinstance(rec[k], str):
                                        if clean_str(rec[k]) == clean_str(extra[e]):
                                            if k in prev and clean_str(
                                                prev[k]
                                            ) != clean_str(rec[k]):
                                                print(
                                                    f"Deleting key: {k} and value: {rec[k]}"
                                                )
                                                del rec[k]
                    elif not e in prev and rec:
                        rec[e] = extra[e]
            f_keys = self.collect_foreign_keys({})
            if f_keys:
                for k in f_keys.keys():
                    if k in extra:
                        if "inventory" in f_keys[k] and not prev["total"]:
                            from utils.cog_pricing import est_price

                            rec = est_price.calculate_cog_from_r_price(rec)
        return rec

    @staticmethod
    async def confirm_if_recorded_exist(model: Any, prev: dict, k: str):
        print(f"Called to confirm if {prev[k]} recorded exist in child!!")
        data = find_fit_model.return_list(await read_stmt.read_stmt(model, prev["id"]))
        if data:
            for d in data:
                if k in d:
                    if prev[k] == d[k]:
                        return "update"
        return "confirm"

    async def find_how_update_occurs_btw_rels(
        self, record: dict, prev: dict, form: tuple, tn, model: Any, extra: dict = None
    ):
        def update_inqs(inqs: dict, k: str, f: str):
            inqs[k] = "+" if f == "update" else "-"

        def check_through_form(l: tuple | str, k: str, inqs: dict):
            if l in form:
                if not isinstance(l, tuple):
                    return update_inqs(inqs, k, l)
            elif isinstance(l, tuple):
                for i in l:
                    if i in form:
                        return update_inqs(inqs, k, i)

        if extra:
            for f in form:
                record = self.check_if_miss(prev, record, extra, f)
        if self.check_inequality(prev, record, extra):
            if self.compare_ts(extra, prev):
                inqs = {}
                for k in prev.keys():
                    if k in record:
                        if isinstance(record[k], type(prev[k])):
                            if not isinstance(prev[k], (float, int)):
                                if clean_str(prev[k]) != clean_str(
                                    read_stmt.check_if_within_flag(k, record[k])
                                ):
                                    print(
                                        f"Found inequality in keys btw {prev[k]} : {record[k]}!!"
                                    )
                                    return ("replace", record)
                                continue
                            l = self.check_linear_update(
                                prev[k],
                                record[k],
                                form[-1],
                                extra[k] if extra and k in extra else None,
                            )
                            if l:
                                if isinstance(l, tuple):
                                    if extra:
                                        if k in extra:
                                            x = self.check_linear_update(
                                                extra[k], record[k], form[-1]
                                            )
                                            if x and x != l:
                                                if x in l:
                                                    update_inqs(inqs, k, x)
                                                elif x in form:
                                                    if form[-1] != "child":
                                                        record[k] = (
                                                            prev[k]
                                                            - extra[k]
                                                            + record[k]
                                                        )
                                                        return (
                                                            x,
                                                            self.check_if_miss(
                                                                prev,
                                                                record,
                                                                extra,
                                                                form[-1],
                                                            ),
                                                        )
                                                else:
                                                    x = self.confirm_if_recorded_exist(
                                                        model, prev, k
                                                    )
                                                    if x in l:
                                                        update_inqs(inqs, k, x)
                                                    else:
                                                        return await self.update_conflict_to_audit_logs(
                                                            record,
                                                            prev,
                                                            tn,
                                                            extra,
                                                            k,
                                                        )
                                            else:
                                                check_through_form(l, k, inqs)
                                        elif form[-1] != "child":
                                            update_inqs(inqs, k, l[0])
                                    elif len(
                                        [
                                            y
                                            for y in record.keys()
                                            if y
                                            in self.return_keys(
                                                find_fit_model.collect_cols(model)
                                            )
                                        ]
                                    ):
                                        update_inqs(inqs, k, l[0])
                                    else:
                                        update_inqs(inqs, k, l[-1])
                                elif l != "conflict":
                                    if l != "replace":
                                        if (
                                            l in form
                                            or l
                                            != self.confirm_if_recorded_exist(
                                                model, prev, k
                                            )
                                        ):
                                            update_inqs(inqs, k, "update")
                                    else:
                                        return (l, record)
                                else:
                                    return await self.update_conflict_to_audit_logs(
                                        record, prev, tn, extra, k
                                    )
                return (inqs, record) if inqs else None
            return await self.update_conflict_to_audit_logs(
                record, prev, tn, extra, "date"
            )
        return None

    @staticmethod
    def check_inequality(rec: dict, nxt: dict, r_rec: dict = None):
        for k in nxt.keys():
            if k in rec:
                if isinstance(nxt[k], type(rec[k])):
                    if rec[k] != read_stmt.check_if_within_flag(k, nxt[k]):
                        if not isinstance(rec[k], int):
                            return True
                    if r_rec:
                        for c in r_rec.keys():
                            if isinstance(r_rec[c], int):
                                if c in nxt:
                                    if c in rec:
                                        if nxt[c] in (rec[c], r_rec[c]):
                                            if nxt[c] == rec[c]:
                                                return False
                        return True
                    elif rec[k] == read_stmt.check_if_within_flag(k, nxt[k]):
                        return False
                    return True
        return False

    @staticmethod
    def check_linear_update(
        act: int | float,
        inc: int | float,
        flag: str,
        rel_d: int | float = None,
        l: float = 100,
    ):
        from math import floor

        def check_if_within_user_err(f: str):
            checks = {"f": (40, 45), "i": (30, 35)}
            if f in checks:
                if inc:
                    if act:
                        if rel_d:
                            print(f"Found rel data of {rel_d}: {act} with flag: {flag}")
                            time.sleep(10)
                            if rel_d > act:
                                if flag != "child":
                                    return "confirm"
                            avg = int((checks[f][0] + checks[f][-1]) * 0.5)
                            r = l - (inc / act) * l
                            r = -1 * r if r < 0 else r
                            if r in range(floor(avg * 0.51)):
                                return "replace"
                        return None
                    elif rel_d:
                        return "update"
                    return "replace"
                return "conflict"
            return None

        if act != inc:
            err = check_if_within_user_err(type(act).__name__[0])
            if not err:
                m = (inc / act) * l
                if m < l:
                    if rel_d:
                        if rel_d != inc:
                            if inc < rel_d:
                                if inc in range(floor(rel_d * 0.3)):
                                    return "deduct"
                                return ("deduct", "update")
                        elif flag != "child":
                            return "deduct"
                    else:
                        return ("deduct", "update")
                return "update"
            return err
        return None

    async def find_user_id(self, record: dict, exclude: tuple = None):
        f_keys = self.collect_foreign_keys()
        for k in f_keys.keys():
            if k in record:
                if k != "user_id":
                    for m in self.models:
                        if not exclude or m not in exclude:
                            if m.__tablename__ in f_keys[k]:
                                records = find_fit_model.return_list(
                                    await read_stmt.read_stmt(m, record[k])
                                )
                                if records:
                                    if "user_id" in records[0]:
                                        return records[0]["user_id"]
                                    return await self.find_user_id(
                                        records[0], exclude + (m,) if exclude else (m,)
                                    )
                else:
                    return record[k]
        return None


upd = FindUpdate()
