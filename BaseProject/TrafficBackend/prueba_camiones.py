from traffic_base.model import CityModel
from traffic_base.agent import Car, Truck

m = CityModel(4)
camiones = list(m.agents_by_type[Truck])
print("Camiones:", len(camiones))
print("Paradas del camión 1:", [s.coordinate for s in camiones[0].stops])

for paso in range(1, 301):
    m.step()
    if paso % 50 == 0:
        print(f"paso {paso}: carros {len(m.agents_by_type.get(Car, []))}, "
              f"llegaron {m.arrived}, "
              f"camión 1 va a la parada {camiones[0].next_stop} "
              f"y está en {camiones[0].cell.coordinate}")