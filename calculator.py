from typing import Any
from collections import defaultdict

def calculate_group_balances(members: list[dict], expenses: list[dict]) -> dict[str, Any]:
    """
    محاسبه دنگ‌ها، مبالغ پرداختی، سهم هر شخص و فرمول تسویه نهایی.
    
    ویژگی‌های پیشرفته:
    - اعضای فعال گروه (Active Members) از الگوریتم کمینه‌سازی تراکنش‌ها (Greedy Debt Settlement) جهت کاهش جابه‌جایی پول استفاده می‌کنند.
    - اعضای سابق یا اخراج‌شده (Ex-Members): بدهی یا طلب آنها به صورت مستقیم (Pairwise Direct) منحصراً با همان فرد/افرادی که برایشان خرج کرده‌اند محاسبه می‌شود و هرگز در محاسبات اعضای فعال جابه‌جا نمی‌شود.
    
    خروجی شامل:
    - total_spent: کل مبلغ خرج شده در گروه
    - member_stats: وضعیت هر عضو (پرداختی، سهم، طلبکاری/بدهکاری)
    - settlements: لیست تراکنش‌های بهینه و مستقیم جهت تسویه حساب کامل
    """
    total_spent = sum(exp["amount"] for exp in expenses if not exp.get("is_settlement"))
    
    # نگاشت شناسه کاربر به اطلاعات کاربر
    users_by_id = {m["id"]: dict(m) for m in members}
    
    # شناسایی و ثبت مشخصات کاربرانی که در فاکتورها هستند اما در اعضای فعلی حضور ندارند (اعضای سابق/اخراج‌شده)
    for exp in expenses:
        p_id = exp["payer_id"]
        if p_id not in users_by_id:
            p_name = exp.get("payer_name") or exp.get("full_name") or "عضو سابق"
            users_by_id[p_id] = {
                "id": p_id,
                "full_name": p_name,
                "display_name": f"{p_name} (خارج شده)",
                "is_ex_member": True
            }
        for share in exp.get("shares", []):
            u_id = share["user_id"]
            if u_id not in users_by_id:
                s_name = share.get("full_name") or share.get("payer_name") or "عضو سابق"
                users_by_id[u_id] = {
                    "id": u_id,
                    "full_name": s_name,
                    "display_name": f"{s_name} (خارج شده)",
                    "is_ex_member": True
                }
    
    # مقدار اولیه برای تمام اشخاص درگیر در گروه
    paid_map = {uid: 0 for uid in users_by_id}
    owed_map = {uid: 0 for uid in users_by_id}
    raw_pairwise = defaultdict(lambda: defaultdict(int))
    
    # تجمیع مبالغ پرداختی و سهم‌ها به همراه ترازسازی و ادغام خودکار
    for exp in expenses:
        payer_id = exp["payer_id"]
        is_settlement = exp.get("is_settlement", 0)
        exp_amount = exp["amount"]
        
        # تجمیع سهم‌های هر کاربر در این فاکتور (حذف موارد تکراری و ادغام)
        user_shares = defaultdict(int)
        for share in exp.get("shares", []):
            user_shares[share["user_id"]] += share["share_amount"]

        # اگر فاکتور معمولی باشد و مجموع سهم‌ها با مبلغ فاکتور تطابق نداشته باشد، تراز دقیق انجام می‌شود
        total_share_amt = sum(user_shares.values())
        if not is_settlement and total_share_amt > 0 and total_share_amt != exp_amount:
            normalized = {}
            allocated = 0
            u_items = list(user_shares.items())
            for idx, (u_id, s_amt) in enumerate(u_items):
                if idx == len(u_items) - 1:
                    adj_share = exp_amount - allocated
                else:
                    adj_share = int(round(s_amt * exp_amount / total_share_amt))
                    allocated += adj_share
                normalized[u_id] = adj_share
            user_shares = normalized

        paid_map[payer_id] = paid_map.get(payer_id, 0) + exp_amount
        for u_id, share_amt in user_shares.items():
            owed_map[u_id] = owed_map.get(u_id, 0) + share_amt

        # ۱. به‌روزرسانی ماتریس بدهی‌های دو‌به‌دو (Pairwise Ledger)
        if is_settlement:
            # تراکنش تسویه: پرداخت‌کننده (بدهکار) به طلبکار واریز کرده است
            if user_shares:
                creditor_id = list(user_shares.keys())[0]
                raw_pairwise[payer_id][creditor_id] -= exp_amount
        else:
            for u_id, share_amt in user_shares.items():
                if u_id != payer_id and share_amt > 0:
                    raw_pairwise[u_id][payer_id] += share_amt

    member_stats = []
    net_balances: dict[int, int] = {}
    all_uids = list(users_by_id.keys())

    for uid in all_uids:
        u = users_by_id[uid]
        paid = paid_map.get(uid, 0)
        owed = owed_map.get(uid, 0)
        net = paid - owed
        net_balances[uid] = net
        
        member_stats.append({
            "user": u,
            "paid": paid,
            "owed": owed,
            "net": net
        })

    # تهاتر دوطرفه خالص بین هر جفت کاربر (مثلاً اگر A به B بدهد و B به A بدهد)
    net_pairwise = defaultdict(lambda: defaultdict(int))
    uid_list = list(users_by_id.keys())
    for i in range(len(uid_list)):
        u1 = uid_list[i]
        for j in range(i + 1, len(uid_list)):
            u2 = uid_list[j]
            d12 = raw_pairwise[u1][u2]
            d21 = raw_pairwise[u2][u1]
            diff = d12 - d21
            if diff > 0:
                net_pairwise[u1][u2] = diff
            elif diff < 0:
                net_pairwise[u2][u1] = -diff

    active_uids = {m["id"] for m in members}
    ex_uids = set(users_by_id.keys()) - active_uids
    settlements = []

    # ۲. تثبیت بدهی‌های مستقیم اعضای خارج‌شده یا اخراج‌شده:
    # بدهی عضو سابق مستقیماً با فردی که برای او پول پرداخت کرده تسویه می‌شود و هرگز به بقیه منتقل نمی‌گردد.
    ex_handled_pairs = set()
    for ex_id in ex_uids:
        # الف) مواردی که این عضو سابق به دیگری بدهکار است
        for cred_id in users_by_id:
            amt = net_pairwise[ex_id].get(cred_id, 0)
            if amt > 0 and (ex_id, cred_id) not in ex_handled_pairs:
                d_u = users_by_id[ex_id]
                c_u = users_by_id[cred_id]
                f_name = d_u.get("display_name") or d_u.get("nickname") or d_u.get("calling_name") or d_u.get("full_name") or "عضو سابق"
                t_name = c_u.get("display_name") or c_u.get("nickname") or c_u.get("calling_name") or c_u.get("full_name") or "عضو"
                settlements.append({
                    "from_user": d_u,
                    "to_user": c_u,
                    "from_user_id": d_u["id"],
                    "to_user_id": c_u["id"],
                    "from_name": f_name,
                    "to_name": t_name,
                    "amount": int(round(amt)),
                    "is_ex_member": True
                })
                ex_handled_pairs.add((ex_id, cred_id))

        # ب) مواردی که شخص دیگری به این عضو سابق بدهکار است
        for debtor_id in users_by_id:
            amt = net_pairwise[debtor_id].get(ex_id, 0)
            if amt > 0 and (debtor_id, ex_id) not in ex_handled_pairs:
                d_u = users_by_id[debtor_id]
                c_u = users_by_id[ex_id]
                f_name = d_u.get("display_name") or d_u.get("nickname") or d_u.get("calling_name") or d_u.get("full_name") or "عضو"
                t_name = c_u.get("display_name") or c_u.get("nickname") or c_u.get("calling_name") or c_u.get("full_name") or "عضو سابق"
                settlements.append({
                    "from_user": d_u,
                    "to_user": c_u,
                    "from_user_id": d_u["id"],
                    "to_user_id": c_u["id"],
                    "from_name": f_name,
                    "to_name": t_name,
                    "amount": int(round(amt)),
                    "is_ex_member": True
                })
                ex_handled_pairs.add((debtor_id, ex_id))

    # ۳. الگوریتم کمینه‌سازی تراکنش‌های تسویه بدهی منحصراً بین اعضای فعال گروه (Active Members):
    active_net = {}
    for m_id in active_uids:
        credit_from_active = sum(net_pairwise[other][m_id] for other in active_uids)
        debt_to_active = sum(net_pairwise[m_id][other] for other in active_uids)
        active_net[m_id] = credit_from_active - debt_to_active

    debtors = []   # بدهکارها بین اعضای فعال
    creditors = [] # طلبکارها بین اعضای فعال

    for uid, net in active_net.items():
        if net < -0.5:
            debtors.append({"user": users_by_id.get(uid, {"id": uid, "full_name": "کاربر"}), "amount": -net})
        elif net > 0.5:
            creditors.append({"user": users_by_id.get(uid, {"id": uid, "full_name": "کاربر"}), "amount": net})
            
    debtors.sort(key=lambda x: x["amount"], reverse=True)
    creditors.sort(key=lambda x: x["amount"], reverse=True)
    
    i = 0
    j = 0
    while i < len(debtors) and j < len(creditors):
        debtor = debtors[i]
        creditor = creditors[j]
        
        transfer_amount = min(debtor["amount"], creditor["amount"])
        
        if transfer_amount > 0:
            d_u = debtor["user"]
            c_u = creditor["user"]
            f_name = d_u.get("display_name") or d_u.get("nickname") or d_u.get("calling_name") or d_u.get("full_name") or "عضو"
            t_name = c_u.get("display_name") or c_u.get("nickname") or c_u.get("calling_name") or c_u.get("full_name") or "عضو"
            settlements.append({
                "from_user": d_u,
                "to_user": c_u,
                "from_user_id": d_u["id"],
                "to_user_id": c_u["id"],
                "from_name": f_name,
                "to_name": t_name,
                "amount": int(round(transfer_amount)),
                "is_ex_member": False
            })
            
        debtor["amount"] -= transfer_amount
        creditor["amount"] -= transfer_amount
        
        if debtor["amount"] < 0.5:
            i += 1
        if creditor["amount"] < 0.5:
            j += 1
            
    return {
        "total_spent": total_spent,
        "member_stats": member_stats,
        "settlements": settlements
    }
