from traffic_base.model import CityModel
from traffic_base.agent import Car

m = CityModel(4)
print("carros al inicio:", len(m.agents_by_type[Car]))
for _ in range(200):
    m.step()
print("step", m.steps, "carros", len(m.agents_by_type.get(Car, [])),
      "creados", m.spawned, "llegaron", m.arrived)