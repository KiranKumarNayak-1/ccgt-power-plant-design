"""
Ideal-gas property model for air and lean combustion gas.

cp(T) = k * (A0 + B0*T)   [kJ/kg/K], T in K.
The linear fit reproduces tabulated air cp within ~1.5 % from 300 K to 1800 K.
Combustion gas (natural gas, ~270 % excess air) is air scaled by K_GAS (more CO2/H2O).
Enthalpy reference: H(298.15 K) = 0.
"""
import numpy as np
from scipy.optimize import brentq

A0, B0 = 0.9456, 2.0e-4          # kJ/kg/K, kJ/kg/K^2
TREF = 298.15                    # K
R_AIR, R_GAS = 0.287, 0.288      # kJ/kg/K
K_GAS = 1.03                     # cp scaling for lean combustion products


def cp(T, k=1.0):
    return k * (A0 + B0 * T)


def H(T, k=1.0):
    """Specific enthalpy [kJ/kg] relative to 298.15 K."""
    return k * (A0 * (T - TREF) + 0.5 * B0 * (T**2 - TREF**2))


def T_from_H(h, k=1.0):
    """Invert H(T): closed-form quadratic."""
    c = h / k + A0 * TREF + 0.5 * B0 * TREF**2
    return (-A0 + np.sqrt(A0**2 + 2.0 * B0 * c)) / B0


def S0(T, k=1.0):
    """Temperature part of entropy [kJ/kg/K]."""
    return k * (A0 * np.log(T) + B0 * T)


def T_isentropic(T1, pr, k, R):
    """Temperature after an isentropic change with pressure ratio pr = p_out/p_in."""
    target = S0(T1, k) + R * np.log(pr)
    return brentq(lambda T: S0(T, k) - target, 100.0, 4500.0)
