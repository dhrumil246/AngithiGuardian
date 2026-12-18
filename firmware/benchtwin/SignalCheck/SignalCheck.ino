// BenchTwin only. MQ-2 virtual input via two equal resistors on GPIO 34.
// No cloud, calls, ppm conversions, DO connection or physical output controls.
int previousSample = -1;

void setup() {
  Serial.begin(115200);
  pinMode(34, INPUT);
}

void loop() {
  int sample = analogRead(34);
  Serial.print("SIMULATED | GPIO34 | raw counts ");
  Serial.print(sample);
  if (previousSample >= 0) {
    Serial.print(" | change ");
    Serial.print(sample - previousSample);
  }
  if (sample == 0 || sample == 4095) {
    Serial.print(" | ADC endpoint: check virtual wiring");
  }
  Serial.println();
  previousSample = sample;
  delay(1000);
}
