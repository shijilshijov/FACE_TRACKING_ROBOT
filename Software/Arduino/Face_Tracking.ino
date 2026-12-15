#include <Servo.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

// Keep these pins and travel limits aligned with the existing robot wiring.
const uint8_t X_SERVO_PIN = 5;
const uint8_t Y_SERVO_PIN = 6;
const uint8_t RED_PIN = 9;
const uint8_t GREEN_PIN = 11;
const uint8_t BLUE_PIN = 10;

const float HOME_X = 90.0f;
const float HOME_Y = 35.0f;
const float X_MIN = 30.0f;
const float X_MAX = 150.0f;
const float Y_MIN = 0.0f;
const float Y_MAX = 70.0f;
const float KP_X = 0.030f;
const float KP_Y = 0.010f;
const float KD_X = 0.005f;
const float KD_Y = 0.005f;
const float DEAD_ZONE_X = 30.0f;
const float DEAD_ZONE_Y = 30.0f;
const float MAX_STEP_X = 1.2f;
const float MAX_STEP_Y = 2.0f;
const float DERIVATIVE_FILTER = 0.25f;
const unsigned long PID_INTERVAL_MS = 20;
const unsigned long HOME_DURATION_MS = 1500;

Servo servoX;
Servo servoY;
float positionX = HOME_X;
float positionY = HOME_Y;
float errorX = 0.0f;
float errorY = 0.0f;
float previousErrorX = 0.0f;
float previousErrorY = 0.0f;
float derivativeX = 0.0f;
float derivativeY = 0.0f;
bool trackingActive = false;
bool homingActive = false;
float homeStartX = HOME_X;
float homeStartY = HOME_Y;
unsigned long homeStartedAt = 0;
unsigned long lastPidAt = 0;

char input[40];
uint8_t inputLength = 0;
bool inputOverflow = false;

void setLed(const char *color) {
  digitalWrite(RED_PIN, strcmp(color, "RED") == 0 ? HIGH : LOW);
  digitalWrite(GREEN_PIN, strcmp(color, "GREEN") == 0 ? HIGH : LOW);
  digitalWrite(BLUE_PIN, strcmp(color, "BLUE") == 0 ? HIGH : LOW);
}

void resetController() {
  previousErrorX = previousErrorY = 0.0f;
  derivativeX = derivativeY = 0.0f;
}

void beginHoming() {
  if (homingActive) return;
  trackingActive = false;
  errorX = errorY = 0.0f;
  resetController();
  homeStartX = positionX;
  homeStartY = positionY;
  homeStartedAt = millis();
  homingActive = true;
}

void processLine(char *line) {
  if (strncmp(line, "LED:", 4) == 0) {
    setLed(line + 4);
    return;
  }
  if (strcmp(line, "HOLD") == 0) {
    trackingActive = false;
    errorX = errorY = 0.0f;
    resetController();
    return;
  }
  if (strcmp(line, "HOME") == 0) {
    beginHoming();
    return;
  }

  char *comma = strchr(line, ',');
  if (comma == NULL) return;
  *comma = '\0';
  // atof is available in the AVR toolchain used by common Arduino boards.
  // Python sends integer coordinate pairs, so no floating-point parser is needed.
  float nextX = (float)atof(line);
  float nextY = (float)atof(comma + 1);

  errorX = nextX;
  errorY = nextY;
  if (homingActive) {
    homingActive = false;
    resetController();
  }
  trackingActive = true;
}

void readSerial() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n') {
      if (!inputOverflow) {
        input[inputLength] = '\0';
        processLine(input);
      }
      inputLength = 0;
      inputOverflow = false;
    } else if (c != '\r') {
      if (inputLength < sizeof(input) - 1) input[inputLength++] = c;
      else inputOverflow = true;
    }
  }
}

float axisStep(float error, float &previous, float &filteredDerivative,
               float kp, float kd, float deadZone, float maxStep, float dt) {
  if (fabs(error) <= deadZone) {
    previous = error;
    filteredDerivative = 0.0f;
    return 0.0f;
  }
  float rawDerivative = dt > 0.0f ? (error - previous) / dt : 0.0f;
  filteredDerivative = DERIVATIVE_FILTER * rawDerivative +
                       (1.0f - DERIVATIVE_FILTER) * filteredDerivative;
  previous = error;
  float output = kp * error + kd * filteredDerivative;
  return constrain(output, -maxStep, maxStep);
}

void updateTracking(unsigned long now) {
  if (homingActive) {
    float progress = (float)(now - homeStartedAt) / (float)HOME_DURATION_MS;
    if (progress >= 1.0f) {
      positionX = HOME_X;
      positionY = HOME_Y;
      homingActive = false;
    } else {
      float smooth = progress * progress * (3.0f - 2.0f * progress);
      positionX = homeStartX + (HOME_X - homeStartX) * smooth;
      positionY = homeStartY + (HOME_Y - homeStartY) * smooth;
    }
    servoX.write((int)(positionX + 0.5f));
    servoY.write((int)(positionY + 0.5f));
    return;
  }

  if (!trackingActive || now - lastPidAt < PID_INTERVAL_MS) return;
  float dt = (float)(now - lastPidAt) / 1000.0f;
  lastPidAt = now;
  positionX = constrain(positionX + axisStep(errorX, previousErrorX, derivativeX,
      KP_X, KD_X, DEAD_ZONE_X, MAX_STEP_X, dt), X_MIN, X_MAX);
  positionY = constrain(positionY + axisStep(errorY, previousErrorY, derivativeY,
      KP_Y, KD_Y, DEAD_ZONE_Y, MAX_STEP_Y, dt), Y_MIN, Y_MAX);
  servoX.write((int)(positionX + 0.5f));
  servoY.write((int)(positionY + 0.5f));
}

void setup() {
  Serial.begin(115200);
  servoX.attach(X_SERVO_PIN);
  servoY.attach(Y_SERVO_PIN);
  servoX.write((int)HOME_X);
  servoY.write((int)HOME_Y);
  pinMode(RED_PIN, OUTPUT);
  pinMode(GREEN_PIN, OUTPUT);
  pinMode(BLUE_PIN, OUTPUT);
  setLed("BLUE");
  lastPidAt = millis();
}

void loop() {
  readSerial();
  updateTracking(millis());
}
