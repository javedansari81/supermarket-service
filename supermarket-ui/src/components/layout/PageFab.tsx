/**
 * Page Floating Action Button
 * Primary page action pinned to the bottom-right corner; with a menu, it opens a list of actions.
 */
import React, { useState } from 'react';
import { alpha, Box, Fab, ListItemText, Menu, MenuItem, Tooltip, useMediaQuery, useTheme } from '@mui/material';
import { Add } from '@mui/icons-material';

interface PageFabMenuItem {
  label: string;
  description?: string;
  icon: React.ReactNode;
  onClick: () => void;
}

type PageFabProps = {
  label: string;
  icon?: React.ReactNode;
} & ({ onClick: () => void; menu?: undefined } | { menu: PageFabMenuItem[]; onClick?: undefined });

const PageFab: React.FC<PageFabProps> = ({ label, onClick, icon, menu }) => {
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const theme = useTheme();
  const isMobile = useMediaQuery(theme.breakpoints.down('md'), { noSsr: true });

  return (
    <>
      <Box sx={{ height: isMobile ? 48 : 56 }} />
      <Tooltip title={isMobile ? label : ''} placement="left">
        <Fab
          variant={isMobile ? 'circular' : 'extended'}
          size={isMobile ? 'medium' : 'large'}
          color="primary"
          aria-label={label}
          aria-haspopup={menu ? 'menu' : undefined}
          aria-expanded={menu ? !!anchor : undefined}
          onClick={menu ? (e) => setAnchor(e.currentTarget) : onClick}
          sx={{
            position: 'fixed',
            bottom: isMobile ? 16 : 24,
            right: isMobile ? 16 : 24,
            zIndex: (t) => t.zIndex.speedDial,
          }}
        >
          {icon ?? (
            <Add sx={{
              mr: isMobile ? 0 : 1,
              transition: 'transform 0.2s',
              transform: anchor ? 'rotate(45deg)' : 'none',
            }} />
          )}
          {!isMobile && label}
        </Fab>
      </Tooltip>
      {menu && (
        <Menu
          anchorEl={anchor}
          open={!!anchor}
          onClose={() => setAnchor(null)}
          anchorOrigin={{ vertical: 'top', horizontal: 'right' }}
          transformOrigin={{ vertical: 'bottom', horizontal: 'right' }}
          sx={{ mt: -1.5 }}
          slotProps={{ paper: { sx: { width: 300, maxWidth: 'calc(100vw - 32px)', borderRadius: 3 } }, list: { sx: { p: 1 } } }}
        >
          {menu.map((item) => (
            <MenuItem key={item.label} onClick={() => { setAnchor(null); item.onClick(); }}
              sx={{ gap: 1.5, p: 1, borderRadius: 2, whiteSpace: 'normal' }}>
              <Box sx={{
                display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0,
                width: 40, height: 40, borderRadius: 2, color: 'primary.main',
                bgcolor: (t) => alpha(t.palette.primary.main, 0.12),
              }}>
                {item.icon}
              </Box>
              <ListItemText primary={item.label} secondary={item.description}
                slotProps={{ primary: { variant: 'body2', sx: { fontWeight: 600 } }, secondary: { variant: 'caption' } }} />
            </MenuItem>
          ))}
        </Menu>
      )}
    </>
  );
};

export default PageFab;
