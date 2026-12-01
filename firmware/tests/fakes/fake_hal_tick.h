#ifndef FAKE_HAL_TICK_H_
#define FAKE_HAL_TICK_H_

#include <stdint.h>

// Same prototype as the STM32 HAL; the fake returns a value set by the test
uint32_t HAL_GetTick(void);

void fakeTickSet(uint32_t tickMs);
void fakeTickAdvance(uint32_t deltaMs);

#endif
