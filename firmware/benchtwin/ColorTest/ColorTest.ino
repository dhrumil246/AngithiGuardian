// BenchTwin isolated common-anode RGB test. No OLED or sensor dependencies.
void setup() {
  Serial.begin(115200);
  pinMode(25, OUTPUT);
  pinMode(26, OUTPUT);
  pinMode(27, OUTPUT);
  digitalWrite(25, HIGH);
  digitalWrite(26, HIGH);
  digitalWrite(27, HIGH);
}

void loop() {
  Serial.println("RED   | D25 LOW");
  digitalWrite(25, LOW);
  delay(2000);
  digitalWrite(25, HIGH);

  Serial.println("GREEN | D26 LOW");
  digitalWrite(26, LOW);
  delay(2000);
  digitalWrite(26, HIGH);

  Serial.println("BLUE  | D27 LOW");
  digitalWrite(27, LOW);
  delay(2000);
  digitalWrite(27, HIGH);

  Serial.println("OFF   | all HIGH");
  delay(2000);
}
