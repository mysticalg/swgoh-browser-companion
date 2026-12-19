"""Dynamic full-balance limits only for ordinary credits (1) and ship credits (19)."""
FULL='balance'
CREDIT_CURRENCIES={1,19}
def validate(value,currency):
 if value==FULL and currency in CREDIT_CURRENCIES:return value
 if type(value)!=int or not 0<=value<=10**12:raise ValueError('Use full available balance for credits/ship credits, or an explicit nonnegative currency limit.')
 return value
def remaining(limit,profile,currency,spent=0):
 validate(limit,currency)
 balance=next((max(0,c['quantity']) for c in profile.get('currencies',[]) if c['type']==currency),0)
 return balance if limit==FULL else min(balance,max(0,limit-spent))
def after_spending(limit,spent):return FULL if limit==FULL else max(0,limit-spent)
def shop_limits(values,allowed):
 if not isinstance(values,dict):raise ValueError('Set per-currency spending limits')
 out={'1':FULL,'19':FULL}
 for key,value in values.items():
  if not str(key).isdigit() or int(key) not in allowed or int(key) in (3,13):raise ValueError('Invalid shop currency limit')
  out[str(int(key))]=validate(value,int(key))
 return out
