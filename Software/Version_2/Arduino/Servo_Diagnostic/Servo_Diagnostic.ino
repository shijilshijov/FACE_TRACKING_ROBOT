#include <Servo.h>

// Standalone hardware check for the v2 wiring. Disconnect the Python app
// before uploading/running this diagnostic sketch.
const uint8_t X_SERVO_PIN = 5;
const uint8_t Y_SERVO_PIN = 6;
const int X_HOME = 90;
const int Y_HOME = 35;
const int TEST_OFFSET = 10;

Servo servoX;
Servo servoY;

void setup() {
  servoX.attach(X_SERVO_PIN);
  servoY.attach(Y_SERVO_PIN);
  servoX.write(X_HOME);
  servoY.write(Y_HOME);
  delay(1000);
}

void loop() {
  // Move one axis at a time to make it easy to identify which servo responds.
  servoX.write(X_HOME - TEST_OFFSET);
  delay(700);
  servoX.write(X_HOME + TEST_OFFSET);
  delay(700);
  servoX.write(X_HOME);
  delay(500);

  servoY.write(Y_HOME - TEST_OFFSET);
  delay(700);
  servoY.write(Y_HOME + TEST_OFFSET);
  delay(700);
  servoY.write(Y_HOME);
  delay(1000);
}
