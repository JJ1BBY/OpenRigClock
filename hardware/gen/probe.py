import sx, sys
LIB = "/usr/share/kicad/symbols/"

def load_symbol(lib, name):
    tree = sx.parse(open(LIB + lib + ".kicad_sym", encoding="utf-8").read())[0]
    syms = {s[1]: s for s in sx.find(tree, "symbol")}
    s = syms[name]
    ext = sx.first(s, "extends")
    if ext:
        parent = syms[ext[1]]
        out = [sx.Sym("symbol"), name]
        props = {p[1]: p for p in sx.find(s, "property")}
        for item in parent[2:]:
            if isinstance(item, list) and item[0] == "property":
                out.append(props.pop(item[1], item))
            elif isinstance(item, list) and item[0] == "symbol":
                sub = list(item)
                sub[1] = name + sub[1][len(ext[1]):]
                out.append(sub)
            else:
                out.append(item)
        s = out
    return s

def pins(sym):
    res = []
    for sub in sx.find(sym, "symbol"):
        for p in sx.find(sub, "pin"):
            at = sx.first(p, "at")
            res.append((sx.first(p, "number")[1], sx.first(p, "name")[1], float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0, str(p[1])))
    return res

if __name__ == "__main__":
    for lib, name in [("Device","R"),("Device","C"),("Device","L"),("Device","LED"),("Device","D_Schottky"),("Device","Polyfuse"),("Device","FerriteBead"),("Transistor_FET","BSS138"),("Regulator_Switching","AP63205WU"),("Connector_Generic","Conn_01x01")]:
        s = load_symbol(lib, name)
        print(name, pins(s), [ (p[1],p[2]) for p in sx.find(s,"property")][:3])
