from time import sleep

from utils.extras import MODELS, clean_str, clean_data, TS_FLAGS, Any


class FindFitToModel:

    def __init__(self):
        self.models = MODELS
        self.ts_flags = TS_FLAGS
        self.l = 'abcdefghijklmnopqrstuvwxyz0123456789-_!@$%^&*()=+"'

    def find_num_meaning(self, s: str, w: float = 0):
        from cmath import sqrt

        for c in s:
            p = s[s.index(c) - 1]
            if c != p:
                if c in self.l:
                    if p in self.l:
                        if self.l.index(c):
                            if self.l.index(p):
                                if self.l.index(c) > self.l.index(p):
                                    w += sqrt(
                                        self.l.index(c) ** 2 + self.l.index(p) ** 2
                                    )
                                else:
                                    w += sqrt(
                                        -(self.l.index(p) ** 2) + self.l.index(c) ** 2
                                    )
        return w

    def compare_meaning_a_to_b(self, a: str | dict, b: str | dict, extra: str = None):
        if isinstance(a, str):
            return len({self.find_num_meaning(clean_str(s), 0) for s in {a, b}}) == 1
        for k in a.keys():
            if k in b:
                w = self.find_num_meaning(clean_str(extra + "_" + k if extra else k))
                x = self.find_num_meaning(clean_str(a[k]))
                if w != x:
                    y = self.find_num_meaning(clean_str(b[k]))
                    if w != y:
                        if x != y:
                            if w * 0.8 <= x >= w:
                                return a
                            elif w * 0.8 <= y >= w:
                                return b
                        return a
                    return b
                return a
        return None

    def fill_gaps(self, edit: str, missing: str, q: str):
        def clean_excess(e: str, query: str):
            for c in query:
                if c in e:
                    while e.count(c) > query.count(c):
                        e = e.replace(c, "")
            return e

        while len(edit) < len(q):
            for m in missing:
                if m in edit:
                    c = q.count(m) - edit.count(m)
                    if c:
                        if c < 0:
                            edit = clean_excess(edit, q)
                        else:
                            idxs = [
                                a if a not in range(len(edit)) or b != edit[a] else None
                                for a, b in enumerate(q)
                                if b == m
                            ]
                            for i in idxs:
                                if i:
                                    edit = edit[:i] + m + edit[i:]
                else:
                    edit = edit[: q.index(m)] + m + edit[q.index(m) :]
        return self.re_arrange_edit([(a, b) for a, b in enumerate(q)], edit) == q

    @staticmethod
    def re_arrange_edit(query: list, edit: str):
        for x, y in query:
            if edit[x] != y:
                edit = edit[:x] + y + edit[x:]
        return edit[: len(query)]

    def check_if_a_compares_b(self, a: str, b: str, un_same: str = None):
        if len(a) >= len(b):
            if a != b:
                if (
                    len(a) > len(b)
                    and a.find(b[: int(len(a) * 0.6)] if len(a) * 0.7 < len(b) else b)
                    != -1
                ):
                    for char in a:
                        if b.find(char) == -1 or b.count(char) < a.count(char):
                            un_same = char if not un_same else un_same + char
                    return self.fill_gaps(b, un_same, a)
                return self.compare_meaning_a_to_b(a, b)
            return True
        return self.check_if_a_compares_b(b, a)

    async def find_fit_via_filename(self, record: dict, name: str = None):
        if name:
            for model in self.models:
                for n in self.clean_m_names(model):
                    if self.check_if_a_compares_b(clean_str(n), clean_str(name)):
                        return await self.find_similarity_in_columns(record, flag=n)
        return await self.find_similarity_in_columns(record)

    async def find_fit_in_model_table_values(
        self, result: list, record: dict, excpt: tuple = None
    ):
        if result:
            for r in result:
                data = self.return_list(await read_stmt.read_stmt(r["m"]))
                if data:
                    for d in data:
                        for k in d.keys():
                            if upd.check_if_k_flag(k) and not len(
                                [a for a in r["k"] if k in a]
                            ):
                                for m in record.keys():
                                    if isinstance(record[m], type(d[k])):
                                        if isinstance(d[k], str):
                                            if self.check_if_a_compares_b(
                                                d[k], record[m]
                                            ):
                                                r["v"] += 1
                                                for x in result:
                                                    if x["m"] != r["m"]:
                                                        rel = relshp.check_if_model_contains_relations(
                                                            x["m"]
                                                        )
                                                        if (
                                                            rel[0]
                                                            in self.clean_m_names(
                                                                r["m"]
                                                            )
                                                            or x["m"].__tablename__[0]
                                                            + "_id"
                                                            in d
                                                        ):
                                                            for y in x["k"]:
                                                                for z in y.keys():
                                                                    if z in upd.return_keys(
                                                                        record.keys()
                                                                    ) and isinstance(
                                                                        record[y[z]],
                                                                        (float, int),
                                                                    ):
                                                                        x["v"] += 1
            return await self.find_greatest_potential_of_exist(
                sorted(result, key=lambda x: x["v"], reverse=True), record, excpt
            )
        return {"error": "Failed to find any model fitting the data!!"}

    async def find_similarity_in_columns(
        self, record: dict, excpt: tuple = None, flag: str = None, result: list = None
    ):
        checked: list = []

        def check_if_aliased(infer: dict):
            def find_in_checked(keys: list, use: list = []):
                for x in keys:
                    for y in x.keys():
                        if isinstance(x[y], str):
                            for chk in checked:
                                if infer["m"] in chk:
                                    if y not in chk[infer["m"]] and x not in use:
                                        use.append(x)
                return use

            for k in infer["k"]:
                chck = {infer["m"]: set()}
                if not checked or k in find_in_checked(infer["k"]):
                    try:
                        if k["okay"]:
                            chck[infer["m"]].add(
                                "".join([x for x in k.keys() if isinstance(k[x], str)])
                            )
                        checked.append(chck)
                    except KeyError:
                        continue
            return infer

        for m in self.models:
            if not excpt or m not in excpt:
                r = {"m": m, "k": [], "v": 0}
                if (
                    ("flag" in record and record["flag"])
                    or flag in self.clean_m_names(m)
                    or flag in self.collect_cols(m)
                ):
                    r["v"] += 1
                for col in m.__table__.c:
                    if not col.key.endswith("id"):
                        for k in record.keys():
                            if not k.endswith("id"):
                                if self.check_if_a_compares_b(
                                    clean_str(col.key), clean_str(k)
                                ):
                                    r["k"].append({col.key: k})
                                    r["v"] += 1
                                else:
                                    r["k"].append({col.key: k})
                                    if not "okay" in self.flag_matching(r):
                                        r["k"] = [
                                            z for z in r["k"] if z != {col.key: k}
                                        ]
                if r["v"] and (r["k"] or "flag" in record and record["flag"]):
                    r["v"] = len(r["k"]) - 1 if r["v"] > len(r["k"]) else r["v"]
                    if result:
                        for x in result:
                            if x["m"] == r["m"]:
                                result = [y for y in result if y != x]
                                r["k"].extend([y for y in x["k"] if y not in r["k"]])
                                if len(r["k"]) > len(x["k"]):
                                    r["v"] += x["v"]
                                break
                            else:
                                x = check_if_aliased(self.flag_matching(x))
                        result.append(check_if_aliased(self.flag_matching(r)))
                    else:
                        result = [r]
        print("First inferences from columns only: \n\t", result)
        return await self.find_fit_in_model_table_values(result, record, excpt)

    @staticmethod
    async def why_infered(record: dict, infer: dict, count: int = 0):
        for i in range(len(infer["k"])):
            for col in infer["m"].__table__.c:
                if col.key in infer["k"][i]:
                    if isinstance(record[infer["k"][i][col.key]], col.type.python_type):
                        count += 1
                        if col.key in upd.return_keys(record.keys()):
                            count += 1
                        elif isinstance(record[infer["k"][i][col.key]], str):
                            count += count * 0.2
                    else:
                        count -= 1
        return count

    def check_rel_exist(self, models: tuple, r: bool = False):
        for m in models:
            rel = relshp.check_if_model_contains_relations(m)
            if rel[0] not in self.clean_m_names(
                models[models.index(m) + 1 if models.index(m) < len(models) - 1 else 0]
            ):
                if not r or len(models) > 2:
                    return self.check_rel_exist(
                        sorted(models, key=lambda x: models.index(x), reverse=True),
                        True,
                    )
            else:
                return True
        return False

    async def find_greatest_potential_of_exist(
        self, result: list, record: dict, excpt: tuple = None, infer: dict = None
    ):

        def check_r_m(cols: list, keys: list):
            return len(cols) * 0.4 < len(keys) < len(cols)

        for r in result:
            if not infer or r["m"] != infer["m"] and r["k"]:
                if infer:
                    if infer["m"] != r["m"] and not self.check_rel_exist(
                        (infer["m"], r["m"])
                    ):
                        infer = self.check_why_v_existed_toward_m(infer, r, record)
                r["v"] += await self.why_infered(record, r, 0)
                if excpt:
                    for e in excpt:
                        rel = relshp.check_if_model_contains_relations(e)
                        if rel[0] in self.clean_m_names(r["m"]) or rel[
                            -1
                        ] in self.collect_cols(r["m"]):
                            r["v"] += 1
                try:
                    if record["flag"] in self.clean_m_names(r["m"]):
                        r["v"] += 1
                except KeyError:
                    pass
                if r["v"] > 0:
                    for k in r["k"]:
                        for x in k.keys():
                            if isinstance(k[x], str):
                                if x in upd.return_keys(record.keys()):
                                    r["v"] += r["v"] / len(r["k"])
                                else:
                                    r["v"] -= r["v"] / len(r["k"])
                    if not infer or r["v"] > infer["v"]:
                        infer = r
        if infer["m"].__tablename__ == "sales":
            print("Sales Infered with values: \n\t", infer)
            sleep(10)
        print(f"Infered: \n\t {infer} \n\t From inferences: \n\t {result}")
        if infer["v"] > len(infer["k"]) or check_r_m(
            self.collect_cols(infer["m"]), infer["k"]
        ):
            if "flag" in record and record["flag"] not in self.clean_m_names(
                infer["m"]
            ):
                return await self.rel_infered_to_record_flag(infer, result, record)
            return await self.normalize_attr(infer, record)
        else:
            print("[FAILED INFER]: \n\t", infer)
            return {"error": "not enough key-data to make any connection to model"}

    @staticmethod
    def return_list(data: Any):
        if data:
            return [data] if not isinstance(data, list) else data
        return None

    async def rel_infered_to_record_flag(
        self, infer: dict, result: list, record: dict, f_infer: dict = None
    ):
        def compare_f_to_i():
            def l(keys: list, k: str):
                return len([x for x in keys if k in x.values()])

            print("Infering through flagged infer and infer due to missing relship!!")
            for k in record.keys():
                if l(infer["k"], k):
                    if not l(f_infer["k"], k):
                        for c in f_infer["m"].__table__.c:
                            if upd.check_if_k_flag(c.key):
                                if isinstance(record[k], c.type.python_type):
                                    f_infer["k"].append({c.key: k})
                                    f_infer["v"] += 1

            return None

        for r in result:
            if record["flag"] in self.clean_m_names(r["m"]):
                for x in result:
                    if x["m"] != r["m"]:
                        r = self.check_why_v_existed_toward_m(r, x, record)
                f_infer = r
                break
        if f_infer:
            if not self.check_rel_exist((infer["m"], f_infer["m"])):
                compare_f_to_i()
            else:
                for k in infer["k"]:
                    for m in k.keys():
                        if k[m] in record and isinstance(record[k[m]], str):
                            for y in f_infer["k"]:
                                if m in y:
                                    f_infer["k"].remove(y)
                            data = self.return_list(
                                await read_stmt.read_stmt(infer["m"], record[k[m]])
                            )
                            if data:
                                for d in data:
                                    for z in d.keys():
                                        if z.endswith("id"):
                                            f_data = self.return_list(
                                                await read_stmt.read_stmt(
                                                    f_infer["m"], d[z]
                                                )
                                            )
                                            if f_data:
                                                print(
                                                    "Flagged data found with values: \n\t",
                                                    f_data,
                                                )
                                                sleep(5)
                                                for a in f_data:
                                                    for b in a.keys():
                                                        if upd.check_if_k_flag(b):
                                                            if isinstance(a[b], str):
                                                                if (
                                                                    a[b]
                                                                    not in d.values()
                                                                ):
                                                                    record[b] = a[b]
            return await self.normalize_attr(f_infer, record)
        return await self.normalize_attr(infer, record)

    @staticmethod
    def clean_m_names(m: Any):
        return {clean_str(m.__name__), clean_str(m.__tablename__)}

    def flag_matching(self, infer: dict):
        from pathlib import Path

        sch_path = Path(__file__).parent.parent.resolve() / "database"
        if isinstance(sch_path, Path):
            if sch_path.is_dir():
                for p in sch_path.iterdir():
                    if p.is_dir():
                        for f in p.iterdir():
                            if f.is_file() and f.name.endswith(".json"):
                                with f.open("r", encoding="utf-8") as file:
                                    from json import load

                                    schema = load(file)
                                    if schema:
                                        for s in schema.keys():
                                            if clean_str(s) in self.clean_m_names(
                                                infer["m"]
                                            ):
                                                for col in infer["k"]:
                                                    if not "okay" in col:
                                                        for c in col.copy().keys():
                                                            if isinstance(col[c], str):
                                                                if c != clean_str(
                                                                    col[c]
                                                                ):
                                                                    if c in schema[s]:
                                                                        if (
                                                                            (
                                                                                clean_str(
                                                                                    col[
                                                                                        c
                                                                                    ]
                                                                                )
                                                                                in [
                                                                                    clean_str(
                                                                                        x
                                                                                    )
                                                                                    for x in schema[
                                                                                        s
                                                                                    ][
                                                                                        c
                                                                                    ]
                                                                                ]
                                                                            )
                                                                            and not "okay"
                                                                            in col
                                                                        ):
                                                                            for (
                                                                                cl
                                                                            ) in infer[
                                                                                "k"
                                                                            ]:
                                                                                if (
                                                                                    cl
                                                                                    != col
                                                                                ):
                                                                                    if (
                                                                                        c
                                                                                        in cl
                                                                                    ):
                                                                                        if (
                                                                                            not "okay"
                                                                                            in cl
                                                                                        ):
                                                                                            col[
                                                                                                "okay"
                                                                                            ] = True
                                                                                            infer[
                                                                                                "v"
                                                                                            ] += 1
                                                                                        break
                                                            else:
                                                                if not "okay" in col:
                                                                    col["okay"] = True
                                                                    infer["v"] += 1
        return infer

    async def normalize_attr(self, infer: dict, record: dict, norm: dict = None):
        def norm_keys(keys: list):
            for k in keys:
                n = keys[keys.index(k) + 1 if keys.index(k) < len(keys) - 1 else 0]
                for x in k.keys():
                    if isinstance(k[x], str):
                        if x in n and isinstance(n[x], str):
                            if x != clean_str(n[x]):
                                if x != clean_str(k[x]):
                                    if "okay" in k:
                                        keys.remove(n)
                                    elif "okay" in n:
                                        keys.remove(k)
                                else:
                                    keys.remove(n)
                            else:
                                keys.remove(k)
            return keys

        if "k" and "m" in infer and record:
            if len(infer["k"]) > 1:
                infer["k"] = norm_keys(infer["k"])
            for k in infer["k"]:
                for x in k.keys():
                    if k[x] in record:
                        if not norm:
                            norm = {x: record[k[x]]}
                        elif not x in norm:
                            norm[x] = record[k[x]]
                        elif "okay" in k and k["okay"]:
                            for l in infer["k"]:
                                if infer["k"].index(l) < infer["k"].index(k):
                                    if x in l and l != k:
                                        if "okay" in l and l["okay"]:
                                            if l != self.compare_meaning_a_to_b(
                                                k, l, infer["m"].__tablename__
                                            ):
                                                norm[x] = record[k[x]]
                                        else:
                                            norm[x] = record[k[x]]
            print(f"Normalized records with values: {norm}")
            return (infer, self.fill_missing_v(record, norm))
        return await self.find_similarity_in_columns(record)

    @staticmethod
    def fill_missing_v(record: dict, norm: dict):
        for k in record.keys():
            if not k in norm:
                norm[k] = record[k]
        print("Normalized fillings with values: \n", norm)
        return clean_data(norm)

    @staticmethod
    def collect_cols(model: Any):
        return [col.key for col in model.__table__.c]

    def check_why_v_existed_toward_m(self, infer: dict, r_mod: dict, record: dict):
        def check_within_infer(keys: list, q: str):
            for k in keys:
                for x in k.keys():
                    if q == x or q == k[x]:
                        return k
            return None

        for x in r_mod["k"]:
            if x not in infer["k"]:
                for y in x.keys():
                    if isinstance(x[y], str):
                        exist = check_within_infer(infer["k"], x[y])
                        if not exist:
                            for col in infer["m"].__table__.c:
                                if not col.key.endswith("id"):
                                    if isinstance(record[x[y]], col.type.python_type):
                                        if self.collect_cols(r_mod["m"]).index(
                                            y
                                        ) == self.collect_cols(infer["m"]).index(
                                            col.key
                                        ):
                                            if not check_within_infer(
                                                infer["k"], col.key
                                            ):
                                                infer["k"].append({col.key: x[y]})
        return infer


find_fit_model = FindFitToModel()
from utils.rel import upd, relshp, read_stmt
