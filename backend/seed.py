"""Create a demo house: rooms, members and the neighbour. Usage:
  python backend/seed.py <HouseTableName> sharma "+91XXXXXXXXXX (Rahul)" "+91XXXXXXXXXX (neighbour)"
Room ids become device (thing) names: sharma-papa, sharma-dadi, ...
"""
import sys

import boto3

table_name, house_id, rahul_phone, neighbour_phone = sys.argv[1:5]
table = boto3.resource("dynamodb").Table(table_name)

items = [
    {"sk": "meta", "name": "Sharma house", "tonightRisk": "high", "outsideC": 4, "lat": "28.61", "lon": "77.21",
     "neighbourName": "Sharma ji", "neighbourPhone": neighbour_phone},
    {"sk": "room#papa", "name": "Papa and Mummy", "sleepers": ["Papa", "Mummy"], "state": "warming"},
    {"sk": "room#dadi", "name": "Dadi’s room", "sleepers": ["Dadi"], "state": "warming"},
    {"sk": "member#Papa", "home": True, "order": 1, "roomId": "papa"},
    {"sk": "member#Mummy", "home": True, "order": 2, "roomId": "papa"},
    {"sk": "member#Dadi", "home": True, "order": 3, "roomId": "dadi"},
    {"sk": "member#Rahul", "home": False, "order": 4, "phone": rahul_phone},
]
with table.batch_writer() as batch:
    for item in items:
        batch.put_item(Item={"houseId": house_id, **item})
print(f"seeded {len(items)} items for house {house_id}")
