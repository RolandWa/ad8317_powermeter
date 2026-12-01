#ifndef APP_H_
#define APP_H_

#include <stdint.h>

void appInit(void);
void appPoll(uint32_t nowMs);
uint32_t appGetTickCount(void);

#endif
