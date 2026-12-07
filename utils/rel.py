from pickle import NONE
import re
from sqlite3 import IntegrityError
from tabnanny import check

from fastapi import Form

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

    async def find_belongs_to(self, tn: str, record: dict, mod: Any, wrote: dict = {}):
        if tn.endswith("tory"):
            record = est_price.calculate_cog_from_r_price(record)
        for model in self.models:
            if tn in find_fit_model.clean_m_names(model):
                rel = self.check_if_model_contains_relations(model)
                f_keys = upd.collect_foreign_keys()
                if rel[-1] in f_keys:
                    if tn not in f_keys[rel[-1]]:
                        for m in self.models:
                            if rel[0] in find_fit_model.clean_m_names(m):
                                self.models.insert(self.models.index(model) + 2, model)
                                model = m
                                break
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
                wrote.update(
                    self.raise_if_db_error(
                        await self.update_write_or_return(model, infer[-1])
                    )
                    if isinstance(infer, tuple)
                    else infer
                )
        return self.raise_if_db_error(wrote)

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
        self.flag = ("child", "parent")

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
                                record[k] = inqs[k] + str(record[k])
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

    def move_through_f_key(self, item: list, model: Any = None):
        for i in item:
            model = self.collect_p_model(i)
            if model:
                return model
        return None

    def find_equality_of_keys(
        self, prev: dict, record: dict, r_d: dict = None, pre_form: tuple = None
    ) -> tuple[str]:
        def collect_within_keys(rec: dict, count: int = 0):
            for k in rec.keys():
                if self.check_if_k_flag(k) and k in record:
                    count += 1
            return count

        if not r_d:
            w = collect_within_keys(prev)
            t = len(self.return_keys(prev.keys()))
            f_keys = self.collect_foreign_keys()
            for f in f_keys.keys():
                if f in prev:
                    if self.move_through_f_key(f_keys[f]):
                        if w == t:
                            if prev.keys() == record.keys():
                                return ("replace", "update", "parent")
                        return ("update", "deduct", "parent")
                    elif w == t:
                        if prev.keys() == record.keys():
                            return "replace"
                        return ("update", "deduct")
                    return ("update", "deduct", "child")
        else:
            for k in r_d.keys():
                if isinstance(r_d[k], (float, int)):
                    if k in (prev and record):
                        l = self.check_linear_update(r_d[k], record[k], prev[k])
                        m = self.check_linear_update(prev[k], record[k], r_d[k])
                        if l != m:
                            if l != "replace":
                                if m != "replace":
                                    return pre_form
                                pre_form = pre_form + (m,)
                            else:
                                pre_form = (
                                    x
                                    for x in pre_form
                                    if pre_form.index(x) != len(pre_form) - 1
                                )
                        else:
                            pre_form = pre_form + (l,)
            return pre_form

    async def find_how_update_occurs_btw_record_prev(
        self,
        prev: dict,
        nxt: dict,
        tn: str,
        r_d: dict = None,
        r: tuple = None,
    ):
        form = self.find_equality_of_keys(prev, nxt, r_d, r)
        print("Form of update received: ", form)
        if not isinstance(form, str):
            if not set(form).isdisjoint(self.flag):
                for f in self.flag:
                    if f in form:
                        for m in self.models:
                            rel = relshp.check_if_model_contains_relations(m)
                            if (tn == rel[0] and f != "parent") or (
                                rel[-1] in prev
                                and tn not in self.collect_foreign_keys()[rel[-1]]
                            ):
                                r_d = await read_stmt.read_stmt_to_dict(
                                    await read_stmt.check_if_update_or_new_entry(
                                        nxt, m, flag=False
                                    )
                                )
                                return await self.find_how_update_occurs_btw_rels(
                                    nxt, prev, form, tn, m, r_d
                                )
            print("Set values lacked parent-child relship checking data itself!!")
            return await self.find_how_update_occurs_btw_rels(nxt, prev, form, tn)
        return form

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
        data = find_fit_model.return_list(await read_stmt.read_stmt(model, prev["id"]))
        if data:
            for d in data:
                if k in d:
                    if prev[k] == d[k]:
                        return "update"
        return "confirm"

    async def find_how_update_occurs_btw_rels(
        self,
        record: dict,
        prev: dict,
        form: tuple,
        tn: str,
        model: Any = None,
        extra: dict = None,
    ):
        print("Checking relship btw act, r_data and incoming!!")

        def update_inqs(inqs: dict, k: str, f: str):
            if f in form:
                inqs[k] = "+" if f == "update" else "-"

        async def check_if_x_is_flag(x: str, k: str):
            if x != "conflict":
                if x != "replace":
                    if x != "confirm":
                        return x
                    elif model:
                        return await self.confirm_if_recorded_exist(model, prev, k)
                elif x in form:
                    return (x, record)
                return await self.find_how_update_occurs_btw_record_prev(
                    prev, record, tn, extra, r=form
                )
            return await self.update_conflict_to_audit_logs(record, prev, tn, extra, k)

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
                            else:
                                l = self.check_linear_update(
                                    prev,
                                    record,
                                    k,
                                    form[-1] if extra else None,
                                    extra if extra and k in extra else None,
                                )
                                if l:
                                    x = await check_if_x_is_flag(l, k)
                                    if x != l:
                                        return x
                                    elif l in form:
                                        update_inqs(inqs, k, l)
                print(f"Inqs found to be: {inqs}")
                return (inqs, record) if inqs else None
            print("Ts conflict existed udating audits conflict!!")
            return await self.update_conflict_to_audit_logs(
                record, prev, tn, extra, "date"
            )
        print("Found equality btw values!!")
        return None

    def collect_p_model(self, tn: str):
        for m in self.models:
            if tn in find_fit_model.clean_m_names(m):
                return m
        return None

    def check_inequality(
        self, rec: dict, nxt: dict, r_rec: dict = None, equal: set = set()
    ):
        for k in nxt.keys():
            if k in rec:
                if isinstance(nxt[k], type(rec[k])):
                    if r_rec:
                        if k in r_rec:
                            if nxt[k] in (rec[k], r_rec[k]):
                                if isinstance(nxt[k], int):
                                    if nxt[k] == rec[k] or nxt[k] in range(rec[k]):
                                        equal.add(k)
                                else:
                                    equal.add(k)
                    if rec[k] != read_stmt.check_if_within_flag(k, nxt[k]):
                        if isinstance(rec[k], float) and r_rec:
                            for x in r_rec.copy().keys():
                                if x in (nxt and rec):
                                    if isinstance(r_rec[x], int):
                                        if nxt[x] in (rec[x], r_rec[x]):
                                            for y in r_rec.copy().keys():
                                                if isinstance(r_rec[y], type(rec[k])):
                                                    f_keys = self.collect_foreign_keys()
                                                    for z in f_keys.keys():
                                                        if z in rec:
                                                            inv = False
                                                            for a in f_keys[z]:
                                                                if self.collect_p_model(
                                                                    a
                                                                ):
                                                                    inv = not inv
                                                            if not inv:
                                                                t = est_price.calculate_cog_from_r_price(
                                                                    r_rec
                                                                )
                                                                if t and t["total"]:
                                                                    if nxt[k] in range(
                                                                        floor(
                                                                            t["total"]
                                                                            * 0.8
                                                                        ),
                                                                        floor(
                                                                            t["total"]
                                                                            * 1.1
                                                                        ),
                                                                    ):
                                                                        equal.add(k)
                    else:
                        equal.add(k)
        return False if equal == self.return_keys(rec.keys()) else True

    @staticmethod
    def check_linear_update(
        act: dict,
        inc: dict,
        k: str,
        flag: str = None,
        rel_d: dict = None,
    ):
        p = {"replace": float(0), "update": float(0), "deduct": float(0)}
        if flag:
            if rel_d:
                p = linear.calc_p(
                    p,
                    ("replace", "update") if flag == "parent" else ("update", "deduct"),
                )
            else:
                p = linear.calc_p(
                    p,
                    ("replace", "update") if flag != "child" else ("update", "deduct"),
                )
        print(f"First of [P]: {p} ")
        return linear.collect_l_movement_data(inc, act, k, p, rel_d, flag)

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

from math import floor


class LinearMovement:
    def __init__(self):
        self.movement = {
            "replace": 0,
            "upd": {
                "update": 0,
                "deduct": 0,
            },
        }

    def collect_p(self, l: int, x: float = 1):
        return x / l

    def collect_l_movement_data(
        self,
        inc: dict,
        act: dict,
        k: str,
        p: dict,
        r_act: dict = None,
        flag: str = None,
    ):
        def check_if_within_user_err(f: str, l: int = 100):
            checks = {"f": (40, 45), "i": (30, 35)}
            if f in checks:
                if inc[k]:
                    if act[k]:
                        if r_act[k]:
                            if r_act[k] > act[k]:
                                if flag == "child":
                                    return "confirm"
                            avg = int((checks[f][0] + checks[f][-1]) * 0.5)
                            r = l - (inc[k] / act[k]) * l
                            r = -1 * r if r < 0 else r
                            if r in range(floor(avg * 0.51)):
                                p = self.calc_p(p)
                    else:
                        p = self.calc_p(p, "replace")
                else:
                    return "conflict"
            return None

        if act[k] != inc[k]:
            err = check_if_within_user_err(type(act).__name__[0])
            if not err:
                return self.find_linear_x_of_upd(
                    self.check_linear_movement(
                        act[k],
                        inc[k],
                        p,
                        r_act[k] if r_act and k in r_act else None,
                        flag,
                    )
                )
            return err
        return None

    @staticmethod
    def calc_p(p: dict, k: str | tuple = None):
        for x in p.keys():
            if p[x]:
                p[x] += (
                    1 / len(p)
                    if not k or x not in k
                    else 1 / len(p) * ((len(p) - 1) / len(p))
                )
            else:
                p[x] = (
                    1 / len(p)
                    if not k or x not in k
                    else 1 / len(p) + (1 / len(p) * ((len(p) - 1) / len(p)))
                )
        return p

    def check_linear_movement(
        self,
        act: int | float,
        inc: int | float,
        p: dict,
        r_act: int | float = None,
        flag: str = None,
    ):
        def return_greater(inc: int | float, prev: int | float):
            return inc > prev

        if flag:
            if return_greater(inc, act):
                if r_act:
                    if return_greater(inc, r_act):
                        if flag != "child":
                            p = self.calc_p(p, ("replace", "update"))
                        else:
                            p = self.calc_p(p, ("update", "deduct"))
                    elif flag != "child":
                        p = self.calc_p(p, ("replace", "update"))
                    else:
                        p = self.calc_p(p, ("update", "deduct"))
                elif flag != "child":
                    p = self.calc_p(p, "replace")
                else:
                    p = self.calc_p(p, "update")
            elif r_act:
                if return_greater(inc, r_act):
                    if flag != "child":
                        p = self.calc_p(p, ("replace", "update"))
                    else:
                        p = self.calc_p(p, ("update", "deduct"))
                elif flag != "child":
                    p = self.calc_p(p, ("replace", "update"))
                else:
                    p = self.calc_p(p, ("update", "deduct"))
            else:
                if flag == "child":
                    p = self.calc_p(p, ("update", "deduct"))
                else:
                    p = self.calc_p(p)
        else:
            p = self.calc_p(p, "replace")
        return p

    def find_linear_x_of_upd(self, p: dict):
        def find_linear_y_of_upd(x: float):
            from cmath import sqrt

            return sqrt(1 - x**x)

        print("Normalizing attr of p to lie in plane of movement!!")
        for k in p.keys():
            if p[k]:
                if k in self.movement:
                    self.movement[k] = (
                        p[k] * self.collect_p(len(self.movement))
                    ) / self.collect_p(len(self.movement))
                elif k in self.movement["upd"]:
                    self.movement["upd"][k] = (
                        p[k] * self.collect_p(len(self.movement["upd"]))
                    ) / self.collect_p(len(self.movement))
        print("Finding greatest of 3ps of exist...")
        for j in p.keys():
            if j == "replace" and self.movement[j]:
                y: float = None
                y_1: str = None
                for a in self.movement["upd"].keys():
                    self.movement["upd"][a] /= find_linear_y_of_upd(self.movement[j])
                    if not y or abs(self.movement["upd"][a]) > abs(y):
                        y = self.movement["upd"][a]
                        y_1 = a
                if abs(y) >= abs(self.movement[j]):
                    print(f"Returning {y_1} with a [P]: {y}")
                    return y_1
                print(f"Returning {j} with a [P]: {self.movement[j]}")
                return j
        print("Moved through movement found [NONE] ")
        return None


linear = LinearMovement()
