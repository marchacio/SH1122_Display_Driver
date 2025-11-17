# File: lib/sh1122.py
# Requires the file 'font5x8.bin' in the root folder of the drive.


# If you have some trouble with 'adafruit_framebuf', check the README file (RTFM!).
import lib.adafruit_framebuf as framebuf

from micropython import const
import time

# --- Display Registers ---
SET_MEM_ADR_MODE = const(0x20)
SET_COL_ADR = const(0x15)
SET_ROW_ADR_RANGE = const(0x75)
SET_COL_ADR_LSB = const(0X0)
SET_COL_ADR_MSB = const(0X10)
SET_DISP_START_LINE = const(0X40)
SET_CONTRAST = const(0X81)
SET_SEG_REMAP = const(0XA0)
SET_ENTIRE_ON = const(0XA4)
SET_NORM_INV = const(0XA6)
SET_MUX_RATIO = const(0XA8)
SET_CTRL_DCDC = const(0XAD)
SET_DISP = const(0XAE)
SET_ROW_ADR = const(0XB0)
SET_COM_OUT_DIR = const(0XC0)
SET_DISP_OFFSET = const(0XD3)
SET_DISP_CLK_DIV = const(0XD5)
SET_PRECHARGE = const(0xD9)
SET_VCOM_DESEL = const(0xDB)
SET_VSEG_LEVEL = const(0XDC)
SET_DISCHARGE_LEVEL = const(0X30)
       
# --- Base Class (inherits from framebuf.FrameBuffer) ---
class SH1122(framebuf.FrameBuffer):

    def __init__(self, width, height):
        self.width = width
        self.height = height
        
        # Calculate buffer for 1-bit per pixel (monochrome)
        # (width * height) / 8 bits per byte
        self.buffer_size = (self.height * self.width) // 8
        self.buffer = bytearray(self.buffer_size)
        
        # Use MVLSB format (native)
        super().__init__(self.buffer, self.width, self.height, framebuf.MVLSB) 
        
        # Initialize the physical display
        self.init_display()

    def init_display(self):
        """Complete initialization sequence for SH1122 (4-bit grayscale)."""
        
        self.write_cmd(SET_DISP | 0x00)  # Display OFF
        
        # --- Basic configuration ---
        self.write_cmd(SET_DISP_CLK_DIV)
        self.write_cmd(0x50)  # Default value
        
        self.write_cmd(SET_MUX_RATIO)
        self.write_cmd(self.height - 1) # Height - 1
        
        self.write_cmd(SET_DISP_OFFSET)
        self.write_cmd(0x00) # No offset
        
        self.write_cmd(SET_DISP_START_LINE | 0x00) # Line 0
        
        # --- SET ADDRESSING MODE ---
        self.write_cmd(SET_MEM_ADR_MODE)
        self.write_cmd(0x00)  # 0x00 = Horizontal Addressing Mode
        
        # --- Voltage configuration (CRITICAL) ---
        self.write_cmd(SET_CTRL_DCDC)
        self.write_cmd(0x8A)  # Enable DCDC (Charge Pump)
        
        self.write_cmd(SET_PRECHARGE)
        self.write_cmd(0x22)  # Pre-charge period
        
        self.write_cmd(SET_VCOM_DESEL)
        self.write_cmd(0x40)  # VCOMH level
        
        self.write_cmd(SET_VSEG_LEVEL)
        self.write_cmd(0x3C)  # VSEG level
        
        self.write_cmd(SET_DISCHARGE_LEVEL)
        self.write_cmd(0x30)  # Discharge level
        
        # --- Orientation and contrast configuration ---
        # 0xA0 = default, 0xA1 = horizontal flip
        self.write_cmd(SET_SEG_REMAP | 0x00) # Or just SET_SEG_REMAP
        # 0xC0 = default, 0xC8 = vertical flip
        self.write_cmd(SET_COM_OUT_DIR | 0x01) # Or just SET_COM_OUT_DIR
        
        self.write_cmd(SET_CONTRAST)
        self.write_cmd(0x80)  # Medium contrast
        
        self.write_cmd(SET_ENTIRE_ON)    # 0xA4: Display follows RAM
        self.write_cmd(SET_NORM_INV)     # 0xA6: Not inverted
        
        time.sleep(0.1)  # Wait 100ms for DCDC to stabilize
        
        self.write_cmd(SET_DISP | 0x01)  # Display ON

    def poweroff(self):
        """Turn the display off."""
        self.write_cmd(SET_DISP | 0x00)

    def poweron(self):
        """Turn the display on."""
        self.write_cmd(SET_DISP | 0x01)

    def contrast(self, contrast):
        """Set contrast (0-255)."""
        self.write_cmd(SET_CONTRAST)
        self.write_cmd(contrast)

    def invert(self, invert):
        """Invert the display colors."""
        self.write_cmd(SET_NORM_INV | (invert & 1))

    def show(self):
        """
        Convert the framebuf buffer (1-bit MVLSB) into
        packed 4-bit grayscale format and send it to the display.
        """
        
        # Destination buffer:
        # 256 pixel width / 2 pixels-per-byte = 128 bytes per row
        # 128 bytes/row * 64 rows = 8192 total bytes
        display_buffer = bytearray(8192) 
        buf_idx = 0
        
        # Iterate each row (y) from 0 to 63
        for y in range(self.height):
            
            # Calculate which page and bit this row y belongs to
            page = y // 8
            bit_in_page = y % 8
            
            # Iterate every pair of columns (x)
            for x_pair in range(self.width // 2): # 0..127
                x1 = x_pair * 2 # Column 1 (e.g. 0)
                x2 = x1 + 1     # Column 2 (e.g. 1)
                
                # --- Get Pixel 1 (from x1, y) ---
                # Find the vertical byte (8 pixels) for x1, page
                idx1 = (page * self.width) + x1
                byte_col1 = self.buffer[idx1] 
                # Extract the correct bit (pixel) for row y
                p1_on = (byte_col1 >> bit_in_page) & 1
                
                # --- Get Pixel 2 (from x2, y) ---
                # Find the vertical byte (8 pixels) for x2, page
                idx2 = (page * self.width) + x2
                byte_col2 = self.buffer[idx2]
                # Extract the correct bit (pixel) for row y
                p2_on = (byte_col2 >> bit_in_page) & 1
                
                # --- Convert and Pack ---
                # Convert from 1-bit (0 or 1) to 4-bit (0x0 or 0xF)
                # 0xF = MAX brightness, 0x0 = OFF
                gs1 = 0xF if p1_on else 0x0 
                gs2 = 0xF if p2_on else 0x0
                
                # Pack the two 4-bit pixels into one byte
                # (gs1 = high 4 bits, gs2 = low 4 bits)
                display_buffer[buf_idx] = (gs1 << 4) | gs2
                buf_idx += 1
        
        # Write the entire 8192-byte buffer
        self.write_data(display_buffer)
        
    # --- Methods to be implemented in the SPI subclass ---
    def write_cmd(self, cmd):
        """Abstract method to send a command."""
        raise NotImplementedError

    def write_data(self, buf):
        """Abstract method to send data."""
        raise NotImplementedError


# --- SPI Class (CircuitPython-compatible) ---
class SH1122_SPI(SH1122):
    """SPI implementation of the SH1122 driver for CircuitPython."""
    
    def __init__(self, width, height, spi, dc, res, cs):
        self.rate = 10 * 1024 * 1024
        
        self.spi = spi
        self.dc = dc
        self.res = res
        self.cs = cs

        # CircuitPython digitalio
        self.dc.switch_to_output(value=False)
        self.res.switch_to_output(value=True)
        self.cs.switch_to_output(value=True)

        # hardware reset
        self.res.value = False
        time.sleep(0.01)
        self.res.value = True

        super().__init__(width, height)
        
    def write_cmd(self, cmd):
        """Send a command byte."""
        while not self.spi.try_lock():
            pass
        try:
            self.spi.configure(baudrate=self.rate, polarity=0, phase=0)
            self.cs.value = True  # Deselect
            self.dc.value = False # Command mode
            self.cs.value = False # Select
            self.spi.write(bytearray([cmd]))
            self.cs.value = True  # Deselect
        finally:
            self.spi.unlock()

    def write_data(self, buf):
        """Send a data buffer."""
        while not self.spi.try_lock():
            pass
        try:
            self.spi.configure(baudrate=self.rate, polarity=0, phase=0)
            self.cs.value = True  # Deselect
            self.dc.value = True  # Data mode
            self.cs.value = False # Select
            self.spi.write(buf)
            self.cs.value = True  # Deselect
        finally:
            self.spi.unlock()