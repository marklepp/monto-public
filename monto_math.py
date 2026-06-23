from monto_core import Environment, symbol, Monto_value, Monto_type, apply, Clean_Ast
from math import cos, sin, log, sqrt, pi, floor, ceil, gcd

def monto_cos(num):
  return Monto_value.from_python(cos(num.value))
def monto_sin(num):
  return Monto_value.from_python(sin(num.value))
def monto_abs(num):
  return Monto_value.from_python(abs(num.value))

def monto_log(*values):
  if len(values) == 2:
    base = values[0]
    exponent = values[1]
  elif len(values) == 3:
    base = apply(values[0], [values[1]])
    exponent = apply(values[0], [values[2]])
  return Monto_value.from_python(log(exponent.value, base.value))

def monto_sqrt(num):
  squareroot = sqrt(num.value)
  closest_int = round(squareroot)
  if closest_int*closest_int == num.value:
    return Monto_value.from_python(closest_int)
  return Monto_value.from_python(squareroot)

def prime_factors(n):
  p = 2
  factors = []
  while n >= (p*p):
    if n % p == 0:
      factors.append(p)
      n = n // p
    else:
      p = p + 1
  factors.append(n)
  return factors

def monto_prime_factors(n):
  n = n.value
  p = 2
  factors = Clean_Ast()
  while n >= (p*p):
    if n % p == 0:
      factors.append(Monto_value.from_python(p))
      n = n // p
    else:
      p = p + 1
  factors.append(Monto_value.from_python(n))
  return factors

def monto_max(lst):
  return max(lst, key=lambda x: x.value)
def monto_min(lst):
  return min(lst, key=lambda x: x.value)

def monto_floor(num):
  return Monto_value.from_python(floor(num.value))
def monto_ceil(num):
  return Monto_value.from_python(ceil(num.value))
def monto_round(num):
  val = num.value
  floored = floor(val)
  if val > 0 and val - floored == 0.5:
    return Monto_value.from_python(ceil(val))
  return Monto_value.from_python(round(val))

def monto_gcd(*ints):
  return Monto_value.from_python(gcd(*map(lambda x: x.value, ints)))

def load(env: Environment):
  env.set(symbol("cos"), Monto_value(Monto_type.function, monto_cos))
  env.set(symbol("sin"), Monto_value(Monto_type.function, monto_sin))
  env.set(symbol("abs"), Monto_value(Monto_type.function, monto_abs))
  env.set(symbol("gcd"), Monto_value(Monto_type.function, monto_gcd))
  env.set(symbol("pi"), Monto_value.from_python(pi))
  env.set(symbol("log-base"), Monto_value(Monto_type.function, monto_log))
  env.set(symbol("log"), Monto_value(Monto_type.function, lambda *x: monto_log(Monto_value.from_python(10),*x)))
  env.set(symbol("sqrt"), Monto_value(Monto_type.function, monto_sqrt))
  env.set(symbol("prime-factors"), Monto_value(Monto_type.function, monto_prime_factors))
  env.set(symbol("max"), Monto_value(Monto_type.function, monto_max))
  env.set(symbol("min"), Monto_value(Monto_type.function, monto_min))
  env.set(symbol("floor"), Monto_value(Monto_type.function, monto_floor))
  env.set(symbol("ceil"), Monto_value(Monto_type.function, monto_ceil))
  env.set(symbol("round"), Monto_value(Monto_type.function, monto_round))
