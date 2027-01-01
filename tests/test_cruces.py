import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cruces as K


def serie(v):
    return pd.Series(np.array(v, float), index=pd.bdate_range("2020-01-01", periods=len(v)))


def test_quita_el_ajuste_por_dividendos():
    real = serie([100, 102, 99, 101, 98, 103, 104]); div = pd.Series([2.0, 1.5], index=[real.index[2], real.index[5]])
    f = np.ones(7)          # como ajusta la fuente: todo lo anterior al pago se multiplica por 1 - pago / cierre de la víspera
    for d, x in div.items():
        i = real.index.get_loc(d); f[:i] *= 1 - x / real.iloc[i - 1]
    assert np.allclose(K.reales(real * f, div), real)
    assert K.reales(real, None) is real


def test_encuentra_los_cruces_y_lo_que_vino_despues():
    c = serie([80 + i * .1 for i in range(200)] + [100 - i * .5 for i in range(1, 101)] + [50 + i for i in range(1, 301)]); x = K.cruces(c)
    assert [t for _, t in x] == [-1, 1]
    a, b = c.rolling(50).mean(), c.rolling(200).mean()
    for i, t in x:
        assert np.sign(a.iloc[i] - b.iloc[i]) == t and np.sign(a.iloc[i - 1] - b.iloc[i - 1]) != t
    i = x[0][0]; d = K.despues(c, i); assert d[0] == round((c.iloc[i + 63] / c.iloc[i] - 1) * 100, 1)
    assert K.despues(c, len(c) - 1) == [None] * 3
    r = K.todos({"A": c, "^I": c, "B": c.iloc[:100]}); assert set(r) == {"A", "^I", "_"} and r["_"]["n"] == 1 and r["A"]["m"][1][0] == 1 and len(r["A"]["u"]) == 2
    r = K.todos({"A": c, "P.PA": c}, {"P.PA"}); assert set(r) == {"A", "P.PA", "_"} and r["_"]["n"] == 1
    assert K.cuenta([[1, -2, None], [3, -4, None]]) == [[2, 0, 2.0], [2, 100, -3.0], [0, None, None]]
