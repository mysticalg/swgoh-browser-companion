"""Dynamic full-balance limits for ordinary credits, ship credits and Galactic War tokens."""
FULL='balance'
CREDIT_CURRENCIES={1,14,19}
def validate(value,currency):
 if value==FULL and currency in CREDIT_CURRENCIES:return value
 if type(value)!=int or not 0<=value<=10**12:raise ValueError('Use full available balance for credits, ship credits or Galactic War tokens, or an explicit nonnegative currency limit.')
 return value
def remaining(limit,profile,currency,spent=0):
 validate(limit,currency)
 balance=next((max(0,c['quantity']) for c in profile.get('currencies',[]) if c['type']==currency),0)
 return balance if limit==FULL else min(balance,max(0,limit-spent))
def after_spending(limit,spent):return FULL if limit==FULL else max(0,limit-spent)
def shop_limits(values,allowed,*,defaults=True):
 if not isinstance(values,dict):raise ValueError('Set per-currency spending limits')
 out={'1':FULL,'19':FULL} if defaults else {}
 for key,value in values.items():
  if not str(key).isdigit() or int(key) not in allowed or int(key) in (3,13):raise ValueError('Invalid shop currency limit')
  out[str(int(key))]=validate(value,int(key))
 return out

def exceeded(limit,spent):
 return limit!=FULL and spent>limit

def currency_spent(result,currency):
 costs=result.get('spent',{})
 if not isinstance(costs,dict):return 0
 value=costs.get(currency,costs.get(str(currency),0))
 return value if type(value)==int and value>0 else 0

def shop_remaining(limits,details,crystals):
 """Share caps across selected stores and blueprint purchases on this account."""
 out={key:after_spending(limit,sum(currency_spent(row,int(key)) for row in details.values() if isinstance(row,dict))) for key,limit in limits.items()}
 out['2']=min(out.get('2',0),crystals)
 return out
