"""Decimal USD model. Supply measured costs, never provider credentials."""
from decimal import Decimal as D
from math import ceil, floor


def forecast(fixed, other, fal, generations, minutes, users=10, revenue="100"):
    fixed, other, fal, minutes, revenue = map(D, (fixed, other, fal, minutes, revenue))
    if min(fixed,other)<0 or min(fal,generations,minutes,users,revenue)<=0:
        raise ValueError("Check monthly usage and prices")
    cost = fixed+(other+fal)*generations
    contribution = revenue/users-(other+fal)*generations/users
    return {
        "monthly_cost": cost, "cost_per_generation":cost/generations,
        "cost_per_user":cost/users, "cost_per_minute":cost/minutes,
        "margin_after_listed_costs":(revenue-cost)/revenue,
        "break_even_payers_same_mix":ceil(fixed/contribution) if contribution>0 else None,
        "fal_cap_volume":floor(D(20)/fal),
        "volume_with_hold":floor(D(18)/fal),
        "affordable_volume":max(0,min(floor(D(18)/fal),floor((revenue-fixed)/(fal+other))))
    }


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("fixed","other","fal","generations","minutes"):
        parser.add_argument(field,type=int if field=="generations" else D)
    parser.add_argument("--users",type=int,default=10)
    parser.add_argument("--revenue",type=D,default=D(100))
    for key,value in forecast(**vars(parser.parse_args())).items():
        print(key,value)
