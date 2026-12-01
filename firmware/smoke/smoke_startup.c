#include <stdint.h>

extern uint32_t _estack;
extern uint32_t _sidata;
extern uint32_t _sdata;
extern uint32_t _edata;
extern uint32_t _sbss;
extern uint32_t _ebss;

extern int main(void);

void Reset_Handler(void);
void Default_Handler(void);

// Only the 16 core Cortex-M vectors; the smoke test enables no interrupts
__attribute__((section(".isr_vector"), used))
void (*const g_vectors[16])(void) = {
	(void (*)(void))(&_estack),
	Reset_Handler,
	Default_Handler,
	Default_Handler,
	Default_Handler,
	Default_Handler,
	Default_Handler,
	0, 0, 0, 0,
	Default_Handler,
	Default_Handler,
	0,
	Default_Handler,
	Default_Handler,
};

void Reset_Handler(void)
{
	uint32_t *src = &_sidata;
	uint32_t *dst = &_sdata;
	while (dst < &_edata) {
		*dst++ = *src++;
	}
	for (dst = &_sbss; dst < &_ebss; dst++) {
		*dst = 0U;
	}
	(void)main();
	for (;;) {
	}
}

void Default_Handler(void)
{
	for (;;) {
	}
}
